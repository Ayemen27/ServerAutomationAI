"""
اختبار PlannerAgent مع Model Router حقيقي
التوصية 1 من PRODUCTION_DEPLOYMENT_GUIDE.md
"""

import asyncio
from dev_platform.agents.planner_agent import PlannerAgent


async def test_real_planner():
    """اختبار PlannerAgent مع model router حقيقي"""
    planner = PlannerAgent()
    
    # طلب بسيط
    request = "بناء تطبيق ويب بسيط لإدارة المهام مع React"
    
    print("🔍 تحليل الطلب...")
    plan = await planner.analyze_user_request(request)
    
    print(f"\n✅ تم التحليل بنجاح!")
    print(f"نوع المشروع: {plan['project_type']}")
    print(f"التقنيات: {', '.join(plan['technologies'])}")
    print(f"عدد المهام: {len(plan['tasks'])}")
    print(f"الوقت المقدر: {plan['resource_estimate']['total_estimated_hours']} ساعة")
    print(f"أيام الإنجاز: {plan['resource_estimate']['estimated_completion_days']} يوم")
    
    # عرض المهام
    print("\n📋 المهام:")
    for task in plan['tasks'][:5]:  # أول 5 مهام
        print(f"  - {task['title']}: {task.get('estimated_hours', 'N/A')}h ({task.get('complexity', 'N/A')})")
    
    return plan


if __name__ == "__main__":
    plan = asyncio.run(test_real_planner())
