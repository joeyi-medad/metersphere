#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE="$ROOT/source"
IMAGE_DIR="${MS_IMAGE_DIR:-$ROOT/image-3.6.11}"
VERSION="${MS_VERSION:-3.6.11-lts}"
IMAGE_TAG="${MS_IMAGE_TAG:-metersphere-ce-allinone:custom-${VERSION}}"
JAVA_HOME="${JAVA_HOME:-/Users/joeyi/Library/Java/JavaVirtualMachines/temurin-22.0.2/Contents/Home}"
MVN_SETTINGS="${MS_MVN_SETTINGS:-$ROOT/scripts/maven-settings-central.xml}"
NPM_REGISTRY="${NPM_REGISTRY:-https://registry.npmjs.org}"
MVN_EXTRA=()
if [ -f "$MVN_SETTINGS" ]; then
  MVN_EXTRA+=("-s" "$MVN_SETTINGS")
fi

echo "[1/6] Building MeterSphere frontend from $SOURCE/frontend"
if [ "${MS_SKIP_FRONTEND:-0}" = "1" ]; then
  echo "  MS_SKIP_FRONTEND=1, reusing existing $IMAGE_DIR/static"
else
  cd "$SOURCE/frontend"
  if [ ! -d node_modules ]; then
    if [ -f package-lock.json ]; then
      NODE_OPTIONS=--dns-result-order=ipv4first npm_config_registry="$NPM_REGISTRY" \
        npm ci --no-audit --no-fund --legacy-peer-deps
    else
      NODE_OPTIONS=--dns-result-order=ipv4first npm_config_registry="$NPM_REGISTRY" \
        npm install --no-audit --no-fund --legacy-peer-deps
    fi
  fi
  NODE_OPTIONS=--max-old-space-size=4096 npm run build
  if [ ! -f "$SOURCE/frontend/dist/index.html" ]; then
    echo "ERROR: frontend build did not produce dist/index.html" >&2
    exit 1
  fi
  rm -rf "$IMAGE_DIR/static"
  mkdir -p "$IMAGE_DIR/static"
  cp -R "$SOURCE/frontend/dist/." "$IMAGE_DIR/static/"
  # Keep an uncompressed index.html so the custom badge/title is always served.
  rm -f "$IMAGE_DIR/static/index.html.gz"
fi

echo "[2/6] Building MeterSphere CE backend from $SOURCE (revision $VERSION)"
cd "$SOURCE"
JAVA_HOME="$JAVA_HOME" mvn -B -T 1C "${MVN_EXTRA[@]}" \
  -DskipTests -DskipAntRunForJenkins -Drevision="$VERSION" \
  -f backend/pom.xml clean install

echo "[3/6] Extracting application jar into image overlay"
APP_JAR="$(find "$SOURCE/backend/app/target" -maxdepth 1 -name '*.jar' ! -name '*original*' | head -n 1)"
if [ -z "$APP_JAR" ]; then
  echo "ERROR: app jar not found under backend/app/target" >&2
  exit 1
fi
rm -rf "$IMAGE_DIR/app-overlay" "$IMAGE_DIR/app-lib"
mkdir -p "$IMAGE_DIR/app-overlay" "$IMAGE_DIR/app-lib"
TMP_EXTRACT="$(mktemp -d)"
trap 'rm -rf "$TMP_EXTRACT"' EXIT
cd "$TMP_EXTRACT"
jar xf "$APP_JAR" BOOT-INF/classes BOOT-INF/lib
cp -R BOOT-INF/classes/. "$IMAGE_DIR/app-overlay/"
cp BOOT-INF/lib/*.jar "$IMAGE_DIR/app-lib/"
# Frontend is served from the built static directory overlaid by the Dockerfile.
rm -rf "$IMAGE_DIR/app-overlay/static"
rm -rf "$IMAGE_DIR/app-overlay/BOOT-INF" "$IMAGE_DIR/app-overlay/META-INF" 2>/dev/null || true

# Preserve patched xpack jar in case the built libs include an upstream copy.
if [ -f "$IMAGE_DIR/general-xpack-impl-${VERSION}.jar" ]; then
  cp "$IMAGE_DIR/general-xpack-impl-${VERSION}.jar" "$IMAGE_DIR/app-lib/general-xpack-impl-${VERSION}.jar"
fi

echo "[4/6] Refreshing baked plugin directory"
rm -rf "$IMAGE_DIR/plugins"
mkdir -p "$IMAGE_DIR/plugins"
cp -R "$ROOT/plugins/protocol-plugins" "$IMAGE_DIR/plugins/"
cp -R "$ROOT/plugins/other-plugins" "$IMAGE_DIR/plugins/"
cp -R "$ROOT/customizations/plugins/jira-plugin" "$IMAGE_DIR/plugins/"

echo "[5/6] Building custom image $IMAGE_TAG"
cd "$ROOT"
docker build --build-arg BASE_IMAGE="${MS_BASE_IMAGE:-metersphere/metersphere-ce-allinone:v${VERSION}}" -t "$IMAGE_TAG" "$IMAGE_DIR"

echo "[6/6] Done: $IMAGE_TAG"
docker image inspect "$IMAGE_TAG" --format '{{.Id}} {{.Architecture}} {{.Size}}'
