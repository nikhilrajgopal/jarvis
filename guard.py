"""Claude Code hook: allows one calendar change, and only if it is exactly the one the user said yes to.
Nothing else grants these tools, so if this script fails, the change is refused."""
import json, os, sys

path = sys.argv[1]
call = json.load(sys.stdin)
try:
    used = path + ".used"
    os.rename(path, used)  # one use only
    with open(used) as f:
        approved = json.load(f)
    os.unlink(used)
    ok = call["tool_name"] == approved["tool"] and call["tool_input"] == approved["input"]
except (OSError, ValueError, KeyError):
    ok = False
print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow" if ok else "deny",
                                         "permissionDecisionReason": "Approved by the user" if ok else "Not the change the user approved"}}))
