"""
JWT Authentication & Session Management
Provides secure authentication using JWT tokens with HttpOnly cookies
"""
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
import jwt
import secrets
from passlib.context import CryptContext
from fastapi import HTTPException, Request, Response
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import logging

logger = logging.getLogger(__name__)

# Password hashing context
# Use argon2 (modern, secure, no length limits) or pbkdf2_sha256 as fallback
pwd_context = CryptContext(
    schemes=["argon2", "pbkdf2_sha256"],
    deprecated="auto",
    argon2__rounds=4
)

# JWT Configuration
JWT_SECRET_KEY = None  # Will be initialized from SecretsManager
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60  # 1 hour
REFRESH_TOKEN_EXPIRE_DAYS = 7


class JWTManager:
    """Manages JWT token creation and verification"""
    
    def __init__(self, secret_key: str):
        self.secret_key = secret_key
        self.algorithm = JWT_ALGORITHM
    
    def create_access_token(
        self, 
        data: Dict[str, Any], 
        expires_delta: Optional[timedelta] = None
    ) -> str:
        """Create a new JWT access token"""
        to_encode = data.copy()
        
        if expires_delta:
            expire = datetime.now(timezone.utc) + expires_delta
        else:
            expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        
        to_encode.update({
            "exp": expire,
            "iat": datetime.now(timezone.utc),
            "jti": secrets.token_urlsafe(16)  # Unique token ID
        })
        
        encoded_jwt = jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
        return encoded_jwt
    
    def verify_token(self, token: str) -> Dict[str, Any]:
        """Verify and decode JWT token"""
        try:
            payload = jwt.decode(
                token, 
                self.secret_key, 
                algorithms=[self.algorithm]
            )
            return payload
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=401, detail="Token has expired")
        except jwt.InvalidTokenError:
            raise HTTPException(status_code=401, detail="Invalid token")
    
    def create_csrf_token(self) -> str:
        """Create a CSRF token"""
        return secrets.token_urlsafe(32)


class SessionStore:
    """In-memory session store for active sessions"""
    
    def __init__(self):
        self._sessions: Dict[str, Dict[str, Any]] = {}
    
    def create_session(self, jti: str, user_id: str, expires_at: datetime, metadata: Optional[Dict] = None):
        """Create a new session"""
        self._sessions[jti] = {
            "user_id": user_id,
            "created_at": datetime.now(timezone.utc),
            "expires_at": expires_at,
            "metadata": metadata if metadata is not None else {}
        }
        logger.info(f"Session created: {jti} for user {user_id}")
    
    def get_session(self, jti: str) -> Optional[Dict[str, Any]]:
        """Get session by JTI"""
        session = self._sessions.get(jti)
        
        # Check if session expired
        if session and session["expires_at"] < datetime.now(timezone.utc):
            self.revoke_session(jti)
            return None
        
        return session
    
    def revoke_session(self, jti: str):
        """Revoke a session"""
        if jti in self._sessions:
            user_id = self._sessions[jti].get("user_id")
            del self._sessions[jti]
            logger.info(f"Session revoked: {jti} for user {user_id}")
    
    def cleanup_expired(self):
        """Remove expired sessions"""
        now = datetime.now(timezone.utc)
        expired_jtis = [
            jti for jti, session in self._sessions.items()
            if session["expires_at"] < now
        ]
        
        for jti in expired_jtis:
            self.revoke_session(jti)
        
        if expired_jtis:
            logger.info(f"Cleaned up {len(expired_jtis)} expired sessions")


class AuthManager:
    """Main authentication manager"""
    
    def __init__(self, secret_key: str):
        self.jwt_manager = JWTManager(secret_key)
        self.session_store = SessionStore()
        self._admin_password_hash = None
    
    def set_admin_password(self, password: str):
        """Set admin password (hashed)"""
        self._admin_password_hash = pwd_context.hash(password)
        logger.info("Admin password set successfully")
    
    def verify_admin_password(self, password: str) -> bool:
        """Verify admin password"""
        if not self._admin_password_hash:
            return False
        return pwd_context.verify(password, self._admin_password_hash)
    
    def login(self, username: str, password: str) -> Optional[str]:
        """
        Authenticate user and create JWT token
        Returns: JWT token if successful, None otherwise
        """
        # For now, we only support admin user
        if username != "admin":
            return None
        
        if not self.verify_admin_password(password):
            return None
        
        # Create JWT token
        token_data = {
            "sub": username,
            "user_id": username,
            "role": "admin"
        }
        
        access_token = self.jwt_manager.create_access_token(token_data)
        
        # Decode to get JTI and expiry
        payload = self.jwt_manager.verify_token(access_token)
        jti = payload["jti"]
        expires_at = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
        
        # Create session
        self.session_store.create_session(
            jti=jti,
            user_id=username,
            expires_at=expires_at,
            metadata={"username": username, "role": "admin"}
        )
        
        logger.info(f"User {username} logged in successfully")
        return access_token
    
    def logout(self, token: str):
        """Logout user and revoke session"""
        try:
            payload = self.jwt_manager.verify_token(token)
            jti = payload["jti"]
            self.session_store.revoke_session(jti)
            logger.info(f"User logged out: {payload.get('user_id')}")
        except HTTPException:
            pass
    
    def verify_access_token(self, token: str) -> Dict[str, Any]:
        """Verify access token and check session"""
        # Verify JWT signature and expiry
        payload = self.jwt_manager.verify_token(token)
        
        # Check if session is still active
        jti = payload["jti"]
        session = self.session_store.get_session(jti)
        
        if not session:
            raise HTTPException(status_code=401, detail="Session expired or revoked")
        
        return payload


# Global auth manager instance
_auth_manager: Optional[AuthManager] = None


def init_auth_manager(secret_key: str, admin_password: str):
    """Initialize global auth manager"""
    global _auth_manager
    _auth_manager = AuthManager(secret_key)
    _auth_manager.set_admin_password(admin_password)
    logger.info("AuthManager initialized")


def get_auth_manager() -> AuthManager:
    """Get global auth manager instance"""
    if _auth_manager is None:
        raise RuntimeError("AuthManager not initialized")
    return _auth_manager
