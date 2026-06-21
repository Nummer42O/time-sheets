#!/usr/bin/env bash

set -euo pipefail

scriptDir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &> /dev/null && pwd)

sourceFile="${1:?"Missing source file."}"
if ! [[ -f ${sourceFile} ]] || ! [[ ${sourceFile} = *.ods ]]; then
  >&2 echo "'${sourceFile}' is not a valid file."
  exit 1
fi
sourceFile="$(realpath "${sourceFile}")"

dirSuffix="${2:-}"

sourceBaseName="$(basename --suffix=".ods" "${sourceFile}")"
sourcesDir="${scriptDir}/test-data/${sourceBaseName}${dirSuffix}/"

mkdir -p "${sourcesDir}"
cd "${sourcesDir}"
unzip -o "${sourceFile}"
