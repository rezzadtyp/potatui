#!/usr/bin/env bash
# Installs potatui, or updates it, for the current user. No root needed.
#
#   curl -fsSL https://raw.githubusercontent.com/rezzadtyp/potatui/main/install.sh | bash
#   curl -fsSL https://raw.githubusercontent.com/rezzadtyp/potatui/main/install.sh | bash -s -- --uninstall
#
# Settings, as environment variables of bash:
#   POTATUI_REPO   GitHub repository to download from
#   POTATUI_BIN    folder for the program (default ~/.local/bin)
#   POTATUI_URL    folder with the release files, in place of GitHub
set -euo pipefail

REPO="${POTATUI_REPO:-rezzadtyp/potatui}"

say() { printf '%s\n' "$*"; }
die() { printf 'potatui install: %s\n' "$*" >&2; exit 1; }

# All in a function that is called on the last line, so half a download does nothing.
main() {
  local bin="${POTATUI_BIN:-${HOME:?HOME is not set}/.local/bin}"
  local target="$bin/potatui"

  case "${1:-}" in
    "") ;;
    --uninstall)
      [ -f "$target" ] || die "there is no $target"
      rm -- "$target"
      say "Removed $target"
      say "Your settings and extensions are still in ${XDG_CONFIG_HOME:-$HOME/.config}/potatui"
      return ;;
    *) die "unknown option $1 (only --uninstall is known)" ;;
  esac

  [ "$(uname -s)" = Linux ] || die "only Linux is supported for now"
  case "$(uname -m)" in
    x86_64 | amd64) ;;
    *) die "there is no build for $(uname -m) yet, only for x86_64" ;;
  esac
  local tool
  for tool in curl tar sha256sum; do
    command -v "$tool" >/dev/null || die "$tool is needed; install it and try again"
  done

  local url="${POTATUI_URL:-}" proto='=https'
  if [ -n "$url" ]; then
    proto='=https,http,file'
  else
    url="https://github.com/$REPO/releases/latest/download"
  fi

  [ ! -d "$target" ] || die "$target is a folder"
  mkdir -p -- "$bin" || die "cannot make $bin"
  # In the same folder, so that the last step replaces the program in one go, even while it runs.
  work="$(mktemp -d "$bin/.potatui.XXXXXX")" || die "cannot write to $bin"
  trap 'rm -rf -- "$work"' EXIT

  local file=potatui-linux-x86_64.tar.gz
  say "Downloading potatui from $url"
  curl -fSL --proto "$proto" --proto-redir "$proto" --retry 2 --progress-bar -o "$work/$file" "$url/$file" || die "cannot download $url/$file"
  curl -fsSL --proto "$proto" --proto-redir "$proto" --retry 2 -o "$work/$file.sha256" "$url/$file.sha256" || die "cannot download the checksum"
  (cd "$work" && sha256sum --check --status "$file.sha256") || die "the download is damaged (wrong checksum); nothing was installed"

  tar -xzf "$work/$file" -C "$work" potatui || die "the download has no potatui in it"
  chmod 755 "$work/potatui"
  mv -f -- "$work/potatui" "$target"

  say "Installed $target"
  case ":$PATH:" in
    *":$bin:"*) say "Start it with: potatui [file or folder]" ;;
    *)
      say ""
      say "$bin is not in your PATH yet. Add this line to ~/.bashrc or ~/.zshrc, then open a new terminal:"
      say "  export PATH=\"$bin:\$PATH\"" ;;
  esac
}

main "$@"
