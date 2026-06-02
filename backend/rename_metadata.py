import os
import glob

# directories to search
dirs = [
    "app/routers",
    "app/engines",
    "app/automation",
    "app/webhooks",
]

for d in dirs:
    for filepath in glob.glob(f"{d}/**/*.py", recursive=True):
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
        
        # Replace metadata= with activity_metadata=
        # Replace .metadata with .activity_metadata (if used for LeadActivityLog)
        # Note: only replace if it's not sqlalchemy's Base.metadata
        if "metadata" in content and "Base.metadata" not in content:
            # simple replacement
            content = content.replace("metadata=", "activity_metadata=")
            content = content.replace("metadata:", "activity_metadata:")
            content = content.replace("payload.metadata", "payload.activity_metadata")
            content = content.replace("metadata=metadata", "activity_metadata=metadata")
            content = content.replace("metadata=payload.activity_metadata", "activity_metadata=payload.activity_metadata")

            with open(filepath, "w", encoding="utf-8") as f:
                f.write(content)
            print(f"Updated {filepath}")
