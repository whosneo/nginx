# nginx:latest

[![Auto build nginx:latest with custom changes](https://github.com/whosneo/nginx/actions/workflows/build.yml/badge.svg)](https://github.com/whosneo/nginx/actions/workflows/build.yml)

This repo will auto build latest nginx with some custom changes.

The shared WordPress FastCGI handler disables upstream retries for PHP scripts
and `/wp-login.php`. Both locations include `snippets/wordpress-fastcgi.conf`.

All persistent Nginx logs are written under `/var/log/nginx`; hosts mount
their log directory there. Denied requests are logged to
`/var/log/nginx/blocked.log` by `snippets/wordpress-security.conf`.
