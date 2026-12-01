# Build PHP dependencies separately so Composer, unzip, and their caches
# do not become part of the runtime image.
FROM php:8.4.28-fpm-trixie AS vendor
WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends unzip \
    && rm -rf /var/lib/apt/lists/*
COPY composer.json composer.lock ./
# Prefer release archives to avoid keeping PHPMailer's Git history in vendor/.
RUN curl -fsSL https://getcomposer.org/download/1.10.9/composer.phar -o /tmp/composer.phar \
    && php /tmp/composer.phar install --prefer-dist --no-dev --no-interaction --no-progress --no-scripts

FROM php:8.4.28-fpm-trixie
WORKDIR /app
COPY requirements.txt ./

#
# adds mysql & mail to php
# installs python for halicrime.py
# installs mariadb-client to ping the db before loading data
#
RUN docker-php-ext-install mysqli \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
    msmtp \
    python3 \
    python3-pip \
    mariadb-client \
    cron \
    && pip install --no-cache-dir --ignore-installed -r requirements.txt --break-system-packages \
    && apt-get purge -y --auto-remove python3-pip \
    && rm -rf /var/lib/apt/lists/*
# Keep only the installed PHP dependencies from the Composer build stage.
COPY --from=vendor /app/vendor ./vendor
COPY ./docker/docker-entrypoint.sh /usr/local/bin/
COPY ./docker/notifier-cron /etc/cron.d/notifier-cron
RUN chmod 0644 /etc/cron.d/notifier-cron && mkdir -p /app/logs
# Copy application sources explicitly to leave local logs, downloaded data,
# and top-level Python bytecode caches out of the image.
COPY halicrime.py notifier.php util.php settings.cfg composer.json composer.lock ./
COPY public_html ./public_html
COPY tests ./tests
ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["php-fpm"]
