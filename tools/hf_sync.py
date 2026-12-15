"""Upload the protocol and the ledger to a Hugging Face dataset repository.
Used by .github/workflows/hf-sync.yml. Needs HF_TOKEN and HF_DATASET (e.g. "user/mensajes-del-futuro")."""
import os
import shutil
import tempfile

from huggingface_hub import HfApi

repo_id = os.environ["HF_DATASET"]
api = HfApi(token=os.environ["HF_TOKEN"])
api.create_repo(repo_id, repo_type="dataset", exist_ok=True)

with tempfile.TemporaryDirectory() as d:
    shutil.copy("hf/README.md", os.path.join(d, "README.md"))
    for name in ["PROTOCOL.md", "PROTOCOLO.md", "QUESTIONS.md", "llms.txt", "status.json", "LICENSE"]:
        if os.path.exists(name):
            shutil.copy(name, os.path.join(d, name))
    os.makedirs(os.path.join(d, "data"))
    src = "ledger/messages.jsonl"
    dst = os.path.join(d, "data", "messages.jsonl")
    if os.path.exists(src):
        shutil.copy(src, dst)
    else:
        open(dst, "w").close()
    for folder in ["uptime", "reflexiones"]:
        if os.path.isdir(folder):
            shutil.copytree(folder, os.path.join(d, folder))
    os.makedirs(os.path.join(d, "tools"))
    shutil.copy("tools/rt1.py", os.path.join(d, "tools", "rt1.py"))
    api.upload_folder(repo_id=repo_id, repo_type="dataset", folder_path=d,
                      commit_message="Sync from GitHub (RT1)")
print("synced", repo_id)
