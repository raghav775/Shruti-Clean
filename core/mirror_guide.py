"""
Mirror → Guide wrapper.
Mirrors the user's emotional state briefly, then gently guides.
Only activates if distress ≥ 1 or if the plan suggests it.
"""

from core.safety import anti_dependency_bridge


def build_mirror_guide(profile: dict, user_msg: str, assistant_reply: str, plan: dict) -> str:
    distress = plan.get("distress", 0)

    # Anti-dependency bridge for high distress
    bridge = anti_dependency_bridge(distress)

    if bridge and bridge.strip() not in assistant_reply:
        return assistant_reply.strip() + "\n\n" + bridge

    return assistant_reply.strip()
