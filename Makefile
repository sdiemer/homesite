DOCKER_IMAGE ?= homesite:latest
DOCKER_WORK_DIR ?= /opt/src
DOCKER_RUN ?= docker run --rm -v ${CURDIR}:${DOCKER_WORK_DIR} --name homesite
PROJECT_PORT ?= 8500

.PHONY: build rebuild push pull lint lint_local deadcode deadcode_local test test_local check_deploy check_deploy_local audit audit_local list_installed_files list_installed_files_local clean check_settings run run_local shell django_shell django_shell_local


build:
	docker build -t ${DOCKER_IMAGE} ${BUILD_ARGS} \
		--build-arg USER_UID=$(shell id -u) \
		--build-arg USER_GID=$(shell id -g) \
		--build-arg DOCKER_WORK_DIR=${DOCKER_WORK_DIR} \
		.

rebuild:BUILD_ARGS = --no-cache
rebuild:build

push:
	docker push ${DOCKER_IMAGE}

pull:
	docker pull --quiet ${DOCKER_IMAGE}

lint:
	${DOCKER_RUN} ${DOCKER_IMAGE} lint_local

lint_local:
	ruff check homesite

deadcode:
	${DOCKER_RUN} ${DOCKER_IMAGE} deadcode_local

deadcode_local:
	vulture --min-confidence 90 --ignore-names args,kwargs homesite

test:
	${DOCKER_RUN} ${DOCKER_IMAGE} test_local

test_local:
	django-admin test homesite --settings=homesite.tests.settings

check_deploy:
	${DOCKER_RUN} ${DOCKER_IMAGE} check_deploy_local

check_deploy_local:
	# Check production settings (with the tests settings to use a temporary data dir)
	django-admin check --deploy --fail-level WARNING --settings=homesite.tests.settings

audit:
	${DOCKER_RUN} ${DOCKER_IMAGE} audit_local

audit_local:
	# Check installed Python packages for known vulnerabilities
	pip-audit --local --skip-editable

list_installed_files:
	${DOCKER_RUN} ${DOCKER_IMAGE} list_installed_files_local

list_installed_files_local:
	# List files installed by the Python package
	make clean
	python3 -m venv /tmp/venv
	cp -a ${DOCKER_WORK_DIR} /tmp/src
	cd /tmp/src && /tmp/venv/bin/pip install .
	cd /tmp/src && /tmp/venv/bin/pip show -f homesite

clean:
	rm -rf .coverage .pytest_cache .local .eggs build dist *.egg-info
	find . -type f -name '*.pyc' -delete
	find . -type d -name __pycache__ -delete

check_settings:
	# Settings file for development
	mkdir -p data/private
	test -f data/private/settings_override.py || printf '%s\n' \
		'# Local settings' \
		'DEBUG = True' \
		'DEBUG_TOOLBAR = True' \
		'SESSION_COOKIE_SECURE = False' \
		'CSRF_COOKIE_SECURE = False' \
		"SECRET_KEY = 'django-insecure-local-development-key'" \
		> data/private/settings_override.py

run:check_settings
	echo 'Serving site on https://localhost:${PROJECT_PORT}'
	${DOCKER_RUN}-run -p ${PROJECT_PORT}:443 --user root ${DOCKER_IMAGE} run_local

run_local:
	rm -f /opt/homesite/data/tmp/*
	nginx -t
	# The systemctl command is not available here
	service nginx start
	/opt/homesite/venv/bin/homesite-control start --autoreload
	# Wait for log files to be ready
	sleep 1
	tail -f /opt/homesite/data/tmp/*.log

shell:
	${DOCKER_RUN} -it --entrypoint /bin/bash ${DOCKER_IMAGE}

django_shell:check_settings
	${DOCKER_RUN} -it ${DOCKER_IMAGE} django_shell_local

django_shell_local:
	django-admin shell --settings=homesite.settings
