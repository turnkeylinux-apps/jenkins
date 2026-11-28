#!/bin/bash
set -Eeuo pipefail

wrapper=${JENKINS_CLI_WRAPPER:-/usr/local/bin/jenkins-cli}
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cat >"$work/java" <<'EOF'
#!/bin/sh
printf '%s\n' "$@"
EOF
chmod +x "$work/java"
export PATH="$work:$PATH" JENKINS_URL=http://localhost:8080

"$wrapper" -auth synthetic set-build-description job 1 -ssh >"$work/local"
grep -Fxq -- '-http' "$work/local"
test "$(tail -n 1 "$work/local")" = -ssh
"$wrapper" -s https://ci.example.test/ -auth synthetic version >"$work/remote"
! grep -Fxq -- '-http' "$work/remote"
"$wrapper" -webSocket -auth synthetic version >"$work/explicit"
! grep -Fxq -- '-http' "$work/explicit"
grep -Fxq -- '-webSocket' "$work/explicit"
"$wrapper" -auth synthetic -s http://localhost:8080/ version >"$work/localhost"
grep -Fxq -- '-http' "$work/localhost"
"$wrapper" -s http://127.0.0.1:8080 -auth synthetic version >"$work/loopback"
grep -Fxq -- '-http' "$work/loopback"
echo 'CLI wrapper local, remote, explicit transport, and command arguments: PASS'
