#!/bin/bash
# shot.sh name breite hoehe
D=$(dirname "$0"); ssh imac 'mkdir -p /tmp/gz3869'; scp -q "$D/$1.html" imac:/tmp/gz3869/
ssh imac "'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' --headless=new --disable-gpu --hide-scrollbars --user-data-dir=/tmp/gz3869/prof --force-device-scale-factor=${4:-1} --window-size=$2,$3 --screenshot=/tmp/gz3869/$1.png file:///tmp/gz3869/$1.html >/dev/null 2>&1 & p=\$!; for i in \$(seq 25); do sleep 1; kill -0 \$p 2>/dev/null || break; done; kill \$p 2>/dev/null; ls /tmp/gz3869/$1.png"
scp -q imac:/tmp/gz3869/$1.png "$D/"
