"""
اختبار التكامل الكامل مع OpsCoordinator
التوصية 1 من PRODUCTION_DEPLOYMENT_GUIDE.md
"""

import asyncio
from dev_platform.agents.ops_coordinator_agent import OpsCoordinatorAgent
from dev_platform.agents.schemas import WorkflowType


async def test_full_integration():
    """اختبار التكامل الكامل مع OpsCoordinator"""
    coordinator = OpsCoordinatorAgent()
    await coordinator.initialize_async()
    
    print("🚀 بدء workflow...")
    workflow_id = await coordinator.start_and_execute_workflow_async(
        workflow_type=WorkflowType.DELIVERY_PIPELINE,
        project_name="Test TODO App",
        user_request="بناء تطبيق مهام بسيط مع HTML و JavaScript",
        parameters={},
        auto_execute=False
    )
    
    print(f"✅ Workflow {workflow_id} بدأ بنجاح")
    
    # متابعة التقدم
    async for update in coordinator.get_progress_stream(workflow_id):
        status = update.get('status', 'unknown')
        progress = update.get('progress_percent', 0)
        message = update.get('message', '')
        
        print(f"📊 [{progress:.0f}%] {status}: {message}")
        
        if status in ['completed', 'failed']:
            break
    
    # الحصول على النتيجة
    workflow = await coordinator.storage.get_workflow(workflow_id)
    if workflow and 'project_plan' in workflow:
        plan = workflow['project_plan']
        print(f"\n✅ ProjectPlan محفوظ بنجاح!")
        print(f"المهام: {len(plan.get('tasks', []))}")
        print(f"التقنيات: {', '.join(plan.get('technologies', []))}")
    
    return workflow


if __name__ == "__main__":
    workflow = asyncio.run(test_full_integration())
