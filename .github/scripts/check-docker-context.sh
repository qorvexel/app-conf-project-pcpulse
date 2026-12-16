#!/bin/sh
# Check Docker's actual ignore semantics using harmless, isolated fixtures.
set -eu

repo_dir=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
probe_dir=$(mktemp -d)
trap 'rm -rf "$probe_dir"' 0

context_dir="$probe_dir/context"
result_dir="$probe_dir/result"
mkdir -p "$context_dir/deploy" "$context_dir/nested/deep" "$context_dir/PCPulse/windows" "$context_dir/PCPulse/server"
cp "$repo_dir/.dockerignore" "$context_dir/.dockerignore"
printf 'FROM scratch\nCOPY . /\n' > "$context_dir/Dockerfile"

excluded='PCPulse/windows/client.py .env .env.prod deploy/.env deploy/.env.local deploy/.env.example.secret nested/deep/.env nested/deep/.env.prod'
examples='PCPulse/server/prilozhenie_servera.py .env.example deploy/.env.example nested/deep/.env.example'

for relative_path in $excluded $examples; do
    printf 'HARMLESS_DOCKER_CONTEXT_MARKER\n' > "$context_dir/$relative_path"
done

docker buildx build --no-cache --progress=plain \
    --output "type=local,dest=$result_dir" "$context_dir"

for relative_path in $excluded; do
    if [ -e "$result_dir/$relative_path" ]; then
        echo "FAIL: Docker context includes $relative_path" >&2
        exit 1
    fi
    echo "EXCLUDED: $relative_path"
done

for relative_path in $examples; do
    if [ ! -f "$result_dir/$relative_path" ]; then
        echo "FAIL: example missing: $relative_path" >&2
        exit 1
    fi
    echo "PRESERVED: $relative_path"
done

echo "PASS: environment files excluded; examples preserved"
