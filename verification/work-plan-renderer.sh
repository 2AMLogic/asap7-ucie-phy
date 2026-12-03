#!/usr/bin/env bash
# Print the installed role file to probe for update_work_plan().
set -eu
roles="${1:?expected the installed Guide roles directory}"
documents="$roles/guide-documents.md"
if [[ -f "$documents" ]] && grep -q '^update_work_plan() {' "$documents"; then
  printf '%s\n' "$documents"
else
  # Monolithic installs keep the renderer here. The guard uses its strict
  # rule if this file is missing or its renderer is unrecognised.
  printf '%s\n' "$roles/guide.md"
fi
