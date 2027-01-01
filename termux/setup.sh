set -eu
cd "$(dirname "$0")/.."
pkg install -y python git ffmpeg rust clang
export CARGO_BUILD_JOBS=1
python -m subasr setup "$@"
