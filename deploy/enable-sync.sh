#!/usr/bin/env bash
# Give ComicVerse its own PostgreSQL in Coolify, so collections can sync between devices.
#
# Run as root on the Coolify server. It shows the plan and changes nothing until you type "yes".
# Safe to run again: it reuses its own database and never replaces an existing setting.
# It never prints a password, and it does not touch any other application or database.
set -euo pipefail

SITE="${COMIC_SITE:-comic.mmverse.app}"
COOLIFY="${COOLIFY_CONTAINER:-coolify}"

fail() { echo; echo "STOPPED: $*"; exit 1; }

command -v docker >/dev/null || fail "docker was not found on this server."
docker inspect "$COOLIFY" >/dev/null 2>&1 || fail "the Coolify container was not found."

# Runs one step inside Coolify, with Coolify's own code.
coolify() {
  docker exec -i -u www-data -e STEP="$1" -e SITE="$SITE" "$COOLIFY" php <<'PHP'
<?php
require '/var/www/html/vendor/autoload.php';
$laravel = require '/var/www/html/bootstrap/app.php';
$laravel->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();

use App\Models\Application;
use App\Models\ScheduledDatabaseBackup;
use App\Models\StandalonePostgresql;
use Illuminate\Support\Facades\Schema;

const DB_NAME = 'comicverse-db';
const VARIABLE = 'COMIC_DATABASE_URL';

function stop(string $why): never { echo "ERROR $why\n"; exit(1); }

try {
    $site = getenv('SITE');
    $apps = Application::all()->filter(fn ($a) => collect(explode(',', (string) $a->fqdn))
        ->contains(fn ($url) => parse_url(trim($url), PHP_URL_HOST) === $site))->values();
    if ($apps->count() !== 1) {
        stop("expected one application for $site, found {$apps->count()}");
    }
    $app = $apps[0];
    $environment = $app->environment;
    $destination = $app->destination;
    $existing = $app->environment_variables()->where('key', VARIABLE)->where('is_preview', false)->first();
    $db = StandalonePostgresql::where('name', DB_NAME)->where('environment_id', $environment->id)->first();

    switch (getenv('STEP')) {
        case 'plan':
            echo 'Coolify version : '.config('constants.coolify.version')."\n";
            echo "Application     : {$app->name} ({$app->git_repository}, {$app->git_branch})\n";
            echo "Project         : {$environment->project->name} / {$environment->name}\n";
            echo 'Database        : '.($db ? 'reuse ' : 'create ').DB_NAME." (PostgreSQL 17, not public)\n";
            echo 'Setting         : '.(filled($existing?->value) ? 'keep existing ' : 'add ').VARIABLE."\n";
            echo "Backup          : every day at 03:30, keep the last 7\n";
            echo "Restart         : {$app->name} only\n";
            break;

        case 'database':
            if (filled($existing?->value) && ! ($db && $existing->value === $db->internal_db_url)) {
                stop(VARIABLE.' already points to another database; nothing was changed');
            }
            if (! $db) {
                $db = create_standalone_postgresql($environment->id, $destination, [
                    'name' => DB_NAME,
                    'description' => 'ComicVerse collection sync',
                    'postgres_user' => 'comicverse',
                    'postgres_db' => 'comicverse',
                ], 'postgres:17-alpine');
                $db->refresh();
            }
            $result = App\Actions\Database\StartDatabase::run($db);
            if (is_string($result)) {
                stop($result);
            }
            echo $db->uuid."\n";
            break;

        case 'connect':
            $db || stop('the database is missing');
            if (blank($existing?->value)) {
                $values = ['value' => $db->internal_db_url, 'is_literal' => true];
                foreach (['is_runtime' => true, 'is_buildtime' => false] as $column => $value) {
                    if (Schema::hasColumn('environment_variables', $column)) {
                        $values[$column] = $value;
                    }
                }
                $existing
                    ? $existing->update($values)
                    : $app->environment_variables()->create(['key' => VARIABLE, 'is_preview' => false] + $values);
            }
            $backup = ScheduledDatabaseBackup::where('database_id', $db->id)
                ->where('database_type', $db->getMorphClass())->first();
            if (! $backup) {
                $backup = ScheduledDatabaseBackup::create([
                    'team_id' => $environment->project->team_id,
                    'database_id' => $db->id,
                    'database_type' => $db->getMorphClass(),
                    'databases_to_backup' => $db->postgres_db,
                    'frequency' => '30 3 * * *',
                    'enabled' => true,
                    'save_s3' => false,
                    'database_backup_retention_amount_locally' => 7,
                ]);
            }
            $id = function_exists('new_public_id') ? new_public_id() : (string) new Visus\Cuid2\Cuid2;
            $result = queue_application_deployment(application: $app, deployment_uuid: $id);
            if (($result['status'] ?? '') === 'queue_full') {
                stop('the deployment queue is full');
            }
            echo ($result['deployment_uuid'] ?? $id)."\n";
            break;

        case 'deployment':
            echo (App\Models\ApplicationDeploymentQueue::where('application_id', $app->id)
                ->latest('id')->first()?->status ?? 'none')."\n";
            break;

        case 'backup':
            $backup = ScheduledDatabaseBackup::where('database_id', $db->id)
                ->where('database_type', $db->getMorphClass())->firstOrFail();
            dispatch(new App\Jobs\DatabaseBackupJob($backup));
            echo "started\n";
            break;

        case 'backup-status':
            $backup = ScheduledDatabaseBackup::where('database_id', $db->id)
                ->where('database_type', $db->getMorphClass())->firstOrFail();
            echo ($backup->executions()->latest('id')->first()?->status ?? 'none')."\n";
            break;
    }
} catch (Throwable $e) {
    // The message only: a stack trace could contain the database password.
    stop(get_class($e).' at '.basename($e->getFile()).':'.$e->getLine());
}
PHP
}

step() { OUT="$(coolify "$1")" || fail "${OUT#ERROR }"; }

echo "=== ComicVerse sync: plan ==="
step plan; echo "$OUT"
echo
read -r -p "Type yes and press Enter to continue: " answer
[ "$answer" = "yes" ] || fail "nothing was changed."

echo; echo "1/4 Database..."
step database; DB="$(tail -n1 <<<"$OUT")"
for _ in $(seq 60); do
  state="$(docker inspect -f '{{.State.Health.Status}}' "$DB" 2>/dev/null || true)"
  [ "$state" = "healthy" ] && break; sleep 5
done
[ "$state" = "healthy" ] || fail "the database did not become healthy. ComicVerse was not changed."
echo "    healthy"

echo "2/4 Setting, daily backup and restart of ComicVerse..."
step connect
for _ in $(seq 120); do
  sleep 5; step deployment; state="$(tail -n1 <<<"$OUT")"
  case "$state" in finished|failed|cancelled*) break;; esac
done
[ "$state" = "finished" ] || fail "the ComicVerse deployment is: $state. The old version normally stays online."
echo "    finished"

echo "3/4 First backup..."
step backup
for _ in $(seq 36); do
  sleep 5; step backup-status; state="$(tail -n1 <<<"$OUT")"
  case "$state" in success|failed) break;; esac
done
echo "    $state"

echo "4/4 Check of the live site..."
# A random key has no collection. 404 proves the app reached the database; 503 means it did not.
key="$(head -c 32 /dev/urandom | base64 | tr '+/' '-_' | tr -d '=\n')"
code=000
for _ in $(seq 12); do
  code="$(curl -s -o /dev/null -m 15 -w '%{http_code}' -H "Authorization: Bearer $key" "https://$SITE/api/sync/v1" || true)"
  [ "$code" = "404" ] && break; sleep 5
done
[ "$code" = "404" ] || fail "the live check answered $code instead of 404."
echo "    the site reads its database"
echo; echo "DONE: ComicVerse sync is on."
