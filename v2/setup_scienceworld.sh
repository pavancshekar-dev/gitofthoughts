#!/usr/bin/env bash
# Userspace JDK 17 + scienceworld + py4j (no sudo). Logs to setup_sw.log.
set -uo pipefail
export PATH="$HOME/.local/bin:$PATH"
export UV_CACHE_DIR=/workspace/.uv_cache
RG=/workspace/retreval_git

echo "=== [$(date)] STEP 1: download Temurin JDK 17 (userspace) ==="
mkdir -p /workspace/jdk17
curl -sL -o /tmp/jdk17.tar.gz "https://api.adoptium.net/v3/binary/latest/17/ga/linux/x64/jdk/hotspot/normal/eclipse?project=jdk"
tar -xzf /tmp/jdk17.tar.gz -C /workspace/jdk17 --strip-components=1
export JAVA_HOME=/workspace/jdk17
export PATH=/workspace/jdk17/bin:$PATH
echo "java -version:"; java -version 2>&1 | head -3

echo "=== [$(date)] STEP 2: pip install scienceworld + py4j into retreval_git venv ==="
uv pip install --python "$RG/.venv/bin/python" scienceworld py4j 2>&1 | tail -6

echo "=== [$(date)] STEP 3: ScienceWorld smoke ==="
JAVA_HOME=/workspace/jdk17 PATH=/workspace/jdk17/bin:$PATH "$RG/.venv/bin/python" - <<'PY' 2>&1 | tail -12
from scienceworld import ScienceWorldEnv
env = ScienceWorldEnv("", envStepLimit=20)
names = env.get_task_names()
print("num task types:", len(names))
print("sample tasks:", names[:5])
env.load(names[0], 0, "")
obs, info = env.reset()
print("obs0:", obs[:120].replace("\n"," "))
va = env.get_valid_actions()
print("num valid actions:", len(va), "| sample:", va[:6])
print("score:", env.get_score())
# variation accessors (verify naming)
for attr in ("get_variations_train","get_variations_test","getVariationsTrain","getVariationsTest"):
    print(attr, "->", hasattr(env, attr))
PY
echo "=== [$(date)] SCIENCEWORLD SETUP DONE ==="
