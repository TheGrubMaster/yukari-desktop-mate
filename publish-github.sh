#!/usr/bin/env bash
# Upload only the release manifest. Never collect files from the user's home.
set -euo pipefail
cd "$(dirname "$0")"
repo=TheGrubMaster/yukari-czy-co-
version=0.16.0
export GH_HOST=github.com
for tool in git gh python3 zstd; do
    command -v "$tool" >/dev/null || { echo "Install $tool before publishing."; exit 1; }
done
if ! gh auth status --hostname github.com >/dev/null 2>&1; then
    gh auth login --hostname github.com --web --git-protocol https --scopes workflow
fi
echo "Preparing both editions for $repo"
gh repo view "$repo" --json nameWithOwner,visibility,viewerPermission
tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT
repo_dir="$tmp/checkout"
# Use the existing GitHub CLI login only for this clone and push.
git_auth() {
    git -c credential.helper= -c 'credential.https://github.com.helper=!gh auth git-credential' "$@"
}
git_auth clone "https://github.com/$repo.git" "$repo_dir"
if git -C "$repo_dir" rev-parse --verify HEAD >/dev/null 2>&1; then
    branch="yukari-v$version"
    git -C "$repo_dir" switch -c "$branch"
else
    branch=main
    git -C "$repo_dir" symbolic-ref HEAD refs/heads/main
fi
python3 release.py --stage "$repo_dir" --out "$tmp/files"
git -C "$repo_dir" add -A
login="$(gh api user --jq .login)"
uid="$(gh api user --jq .id)"
git -C "$repo_dir" -c "user.name=$login" -c "user.email=$uid+$login@users.noreply.github.com" commit -m "Yukari $version for Windows and Arch Linux"
git_auth -C "$repo_dir" push origin "HEAD:refs/heads/$branch"
commit="$(git -C "$repo_dir" rev-parse HEAD)"
echo "Uploaded source to https://github.com/$repo/tree/$branch"
gh release create "v$version" --repo "$repo" --target "$commit" --draft \
    --title "Yukari $version" --notes "Windows launcher, combined sources and unsigned Arch Linux package. See README.md and WINDOWS.md." \
    "$tmp/files/"*.zip "$tmp/files/"*.pkg.tar.zst
echo "A draft release is ready at https://github.com/$repo/releases"
