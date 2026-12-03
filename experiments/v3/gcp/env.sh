# Sourced by the v3 launchers. Account values stay in the environment.
: "${GCP_PROJECT:?Set GCP_PROJECT to your Google Cloud project id}"
: "${GCP_SERVICE_ACCOUNT:?Set GCP_SERVICE_ACCOUNT to the compute service-account email}"
PROJECT=$GCP_PROJECT
SA=$GCP_SERVICE_ACCOUNT
BUCKET=$GCP_PROJECT

# Print a temp startup script that exports GCP_PROJECT, then the committed script.
# The caller deletes the file. The project id is not written into the repository.
write_startup() {
  _src=$1
  _dest=$(mktemp)
  _quoted=$(python3 -c 'import shlex, sys; print(shlex.quote(sys.argv[1]))' "$GCP_PROJECT")
  {
    printf 'export GCP_PROJECT=%s\n' "$_quoted"
    cat "$_src"
  } > "$_dest"
  printf '%s\n' "$_dest"
}
