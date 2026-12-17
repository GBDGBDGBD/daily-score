#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(uname -sm) == 'Linux x86_64' ]] || { echo 'Use a Linux x86_64 cloud runner'; exit 1; }
if [[ $EUID == 0 ]] || sudo -n true 2>/dev/null; then
  if [[ $EUID == 0 ]]; then admin=(); else admin=(sudo -n); fi
  "${admin[@]}" apt-get update -qq
  "${admin[@]}" apt-get install -y --no-install-recommends ca-certificates curl xz-utils python3-venv libgl1 libegl1 libx11-6 libxi6 libxrender1 libxfixes3 libxkbcommon0 libsm6 libxxf86vm1 libxinerama1 libwayland-client0 libxrandr2
else
  echo "No admin privileges. Using preinstalled system libraries."
  python3 -c "import venv,ensurepip"
fi
mkdir -p cloud3d/.runtime
cd cloud3d/.runtime
v=blender-4.5.3-linux-x64
if [[ ! -x "$v/blender" ]]; then
 for origin in https://download.blender.org https://mirror.clarkson.edu/blender; do
   if curl --fail --location --proto "=https" --retry 2 --max-time 360 "$origin/release/Blender4.5/$v.tar.xz" -o archive.tar.xz; then break; fi
 done
 echo '975c58fcb244273838534bba771e64ad87739216b0f9b39a888531a49a72d845  archive.tar.xz' | sha256sum -c -
 tar -xf archive.tar.xz
 rm archive.tar.xz
fi
ln -sfn "$v/blender" blender
./blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python-expr 'import bpy,numpy; assert bpy.app.background and bpy.app.version==(4,5,3)'
python3 -m venv venv
venv/bin/pip install --only-binary=:all: -r ../requirements.txt
