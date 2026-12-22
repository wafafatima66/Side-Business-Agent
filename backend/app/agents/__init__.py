from . import blog, checks, instagram, stubs

AGENTS = {
    # You start these from the dashboard
    "instagram": instagram.run,
    "blog": blog.run,
    "video": stubs.video,
    # These run by themselves (see scheduler.py)
    "analytics": checks.analytics,
    "weekly_check": checks.weekly_check,
    "strategy": stubs.strategy,
}
