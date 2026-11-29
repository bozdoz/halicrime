# halicrime

Automated crime event Twitter feed bot for Halifax, NS

## developing

1. cp .env-example .env
2. update env variables (GOOGLE_API_KEY, MAIL_HOST, etc.)
3. docker-compose up [-d]
4. go to http://localhost:1902

## debugging

#### retrigger entrypoint scripts

`docker-compose restart`

#### follow logs

`docker-compose logs -f`

#### check service status

`docker-compose ps`

#### destroy containers and data

`docker-compose down -v`

#### run commands in container

`docker-compose exec php bash`

#### rebuild docker containers

`docker-compose up -d --build`

or just:

`docker-compose build`

#### run a one-off script in a container

`docker-compose exec php python3 halicrime.py load_data`

and:

`docker-compose exec php php notifier.php`

The map displays events from the last 30 days. Imports run at container startup
and at 22:00 on Mondays and Fridays in the container's timezone. Scheduled import
and notifier output is saved to `logs/scheduled-import.log`; import summaries and
row errors are saved to `logs/halicrime.log`.

To restore missing data, run the import command above. It reconciles the feed
with the database even when the downloaded file has not changed.
ArcGIS may return an `InProgress` response while generating its export. The
importer retries this response and preserves the cached GeoJSON if it is still
unavailable after four attempts.

Run the import regression tests without sending notifications:

`docker-compose run --rm --no-deps --entrypoint python3 php -m unittest discover -s tests -v`

## db backup and restoration

#### Backup

`docker-compose exec mysql bash -c 'mysqldump -u "$MYSQL_USER" -p"$MYSQL_PASSWORD" --databases db' > ./docker/db_dump.sql`

#### Restore

##### Option 1:

`docker-compose exec -T mysql bash -c 'mysql -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" --force' < ./docker/db_dump.sql`

##### Option 2:

On a fresh install, have the sql dump as a volume in docker-compose.yml:

`- ./docker/db_dump.sql:/docker-entrypoint-initdb.d/db_dump.sql`

## Output as CSV

```sh
docker-compose exec mysql bash -c 'mysql -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" -e "select * from db.events" | sed "s/\t/,/g"' > events.csv
```
