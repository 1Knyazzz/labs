# Практикум DevOps и защиты ПО

Учебный проект User Service на FastAPI с Docker Compose, Kubernetes и Ansible. В папке `kafka/` находится отдельный стенд обмена сообщениями. Отчёты и подтверждения запуска собраны в `reports/`.

- [Практическая № 1 · Git](reports/01-git.md)
- [Практическая № 2 · GitLab и Runner](reports/02-gitlab.md)
- [Практическая № 3 · FastAPI](reports/03-fastapi.md)
- [Практическая № 4 · Kafka](reports/04-kafka.md)
- [Практическая № 5 · QA](reports/05-qa.md)
- [Проект развёртывания](reports/devops-deployment.md)
- [Архитектура EduCloud](reports/lab01-architecture.md)
- [Статический анализ](reports/lab-sast.md)
- [JWT-аутентификация](reports/lab-jwt.md)
- [Мониторинг](reports/lab-monitoring.md)
- [Защитный аудит Kubernetes](reports/lab-audit.md)

## Запуск User Service

```bash
docker compose build
ansible-playbook ansible/deploy.yml
curl --fail http://127.0.0.1:8000/health
```

OpenAPI доступен на `/docs`. Для доступа к удалённой ВМ используй SSH-туннель к порту 8000. User Service и уведомления хранят только синтетические данные для практикума.

## Проверки

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
pre-commit run --all-files
python -m pytest --cov=app --cov=qa
bandit -r app qa -ll -ii
```

Для pre-commit файлы должны отслеживаться Git. Историю упражнения по ветвлению можно восстановить командой `git clone reports/git-practice.bundle git-practice`.

## Kubernetes

В локальном кластере с k3d импортируй `user-service:lab`, примени `k8s/user-service.yaml` и проверь состояние Deployment. Манифест мониторинга `k8s/monitoring.yaml` использует Secret `lab-grafana-admin` с ключом `password`. Для доступа к внутреннему сервису можно использовать `kubectl port-forward svc/user-service 8000:8000`.

### Централизованные логи и учебный инцидент

В том же namespace, где работают User Service и Grafana, примени манифесты и загрузи дашборд.

```bash
kubectl apply -f k8s/logging.yaml -f k8s/incident.yaml
kubectl create configmap lab-incident-dashboard \
  --from-file=incident.json=k8s/incident-dashboard.json \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f k8s/monitoring.yaml
kubectl rollout restart deploy/lab-prometheus deploy/lab-grafana
kubectl rollout status deploy/lab-loki
kubectl rollout status deploy/lab-alloy
kubectl rollout status deploy/lab-incident
kubectl rollout status deploy/lab-prometheus
kubectl rollout status deploy/lab-grafana
kubectl exec -i deploy/user-service -- python -u - < scripts/verify-incident.py
```

Дашборд `Incident Investigation Dashboard` доступен в Grafana. Для просмотра открой SSH-туннель к ВМ и проброс порта через kubectl. Тестовый сервис остаётся внутри Kubernetes и возвращает 503 только для маршрута `/simulate`.

## Kafka

```bash
cd kafka
docker compose build
docker compose up -d
```

Producer доступен на порту 8002, Kafka UI — на 8082. На удалённой ВМ к обоим портам можно подключиться через SSH-туннель.
