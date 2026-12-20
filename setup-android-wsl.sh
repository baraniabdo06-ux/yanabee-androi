#!/usr/bin/env bash
set -euo pipefail
sudo apt-get update
sudo apt-get install -y \
  python3 python3-venv python3-pip \
  build-essential git zip unzip \
  openjdk-17-jdk \
  autoconf automake libtool pkg-config \
  zlib1g-dev libncurses-dev libffi-dev libssl-dev \
  libltdl-dev cmake ccache
if [[ -x /usr/lib/jvm/java-17-openjdk-amd64/bin/java ]]; then
  sudo update-alternatives --set java /usr/lib/jvm/java-17-openjdk-amd64/bin/java || true
  sudo update-alternatives --set javac /usr/lib/jvm/java-17-openjdk-amd64/bin/javac || true
fi

echo "تم تجهيز متطلبات النظام. نفّذ الآن: bash build-android-wsl.sh"
