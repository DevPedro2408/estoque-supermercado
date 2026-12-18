#!/bin/bash
# O "python manage.py test" cria um banco temporário chamado test_<DB_NAME>.
# Este script dá ao usuário da aplicação permissão para criar e apagar esse banco.
# Roda só na primeira vez que o volume é criado.
set -e
mysql -uroot -p"$MYSQL_ROOT_PASSWORD" <<SQL
GRANT ALL PRIVILEGES ON \`test_${MYSQL_DATABASE}\`.* TO '${MYSQL_USER}'@'%';
FLUSH PRIVILEGES;
SQL
