#!/usr/bin/env bash
# Symlink every skills/<name> of this repository into ~/.claude/skills/<name>.
#
#   ./install.sh              link every skill; a second run changes nothing
#   ./install.sh --uninstall  remove only the symlinks that point into this repository
#
# A real directory (not a symlink) at the destination is left untouched and reported on stderr.
# CLAUDE_SKILLS_DIR overrides the destination (default ~/.claude/skills).

set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
dest="${CLAUDE_SKILLS_DIR:-$HOME/.claude/skills}"
mode="${1:-install}"

case "$mode" in
  install|--uninstall) ;;
  -h|--help) sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
  *) echo "usage: install.sh [--uninstall]" >&2; exit 1 ;;
esac

# Physical path a symlink points to (one level), or empty when not a symlink.
link_target() {
  local link="$1" target
  [ -L "$link" ] || return 0
  target="$(readlink "$link")"
  case "$target" in
    /*) ;;
    *) target="$(dirname "$link")/$target" ;;
  esac
  if [ -d "$target" ]; then
    (cd "$target" && pwd -P)
  else
    printf '%s/%s\n' "$(cd "$(dirname "$target")" 2>/dev/null && pwd -P)" "$(basename "$target")"
  fi
}

found=0
for dir in "$repo"/skills/*/; do
  [ -f "$dir/SKILL.md" ] || continue
  found=1
  src="${dir%/}"
  name="$(basename "$src")"
  link="$dest/$name"

  if [ "$mode" = "--uninstall" ]; then
    if [ -L "$link" ]; then
      target="$(link_target "$link")"
      case "$target" in
        "$repo"/skills/*) rm "$link"; echo "removed $link" ;;
        *) echo "kept $link (points outside this repository: $target)" ;;
      esac
    elif [ -e "$link" ]; then
      echo "kept $link (not a symlink)" >&2
    fi
    continue
  fi

  if [ -L "$link" ]; then
    target="$(link_target "$link")"
    if [ "$target" = "$src" ]; then
      echo "ok $name (already linked)"
    else
      ln -sfn "$src" "$link"
      echo "relinked $name -> $src (was $target)"
    fi
  elif [ -e "$link" ]; then
    echo "skip $name: $link exists and is not a symlink; move it away to link this repository's skill" >&2
  else
    mkdir -p "$dest"
    ln -s "$src" "$link"
    echo "linked $name -> $src"
  fi
done

if [ "$found" = 0 ]; then
  echo "no skills/<name>/SKILL.md found under $repo" >&2
fi
exit 0
