# Оценка причины долгого инцидента

## Зачем это бизнесу

Служба поддержки видит, что инциденты идут долго, и слышит гипотезу: «виноват этап Reassignment» или «виноват Update». Менять процесс по такой фразе дорого. Сервис отвечает числом: на сколько часов инциденты с этим этапом длиннее или короче похожих инцидентов, и выдерживает ли оценка проверку случайным фактором.

Если интервал включает ноль или случайный фактор даёт такой же эффект, гипотезу не стоит класть в основу решения. Оценка учитывает только число шагов, месяц и группу. Тяжести поломки в журнале нет, поэтому результат остаётся оценкой, а не доказанной причиной.

## Как устроено

```mermaid
flowchart LR
  csv[Detail_Incident_Activity.csv]
  train[Обучение один раз]
  airflow[Airflow витрина]
  pg[(PostgreSQL)]
  ui[Streamlit]
  mq[RabbitMQ]
  worker[Воркер]
  graf[Grafana]
  csv --> train
  csv --> airflow --> pg
  train --> worker
  ui --> mq --> worker
  worker --> pg
  pg --> ui
  pg --> graf
```

Модель Double ML (EconML LinearDML) обучается один раз и больше не переобучается. Airflow раз в сутки только пересобирает витрину: одна строка на инцидент. Интерфейс кладёт в очередь название этапа. Воркер загружает готовую модель и записывает эффект в часах.

## Стек

Python, pandas, scikit-learn, EconML, DoWhy, PostgreSQL, RabbitMQ, Airflow, Streamlit, Grafana. Всё поднимается из `docker-compose.yml`. Зависимости Python перечислены в `requirements.txt`.

## Данные

Файл `data/Detail_Incident_Activity.csv` (BPIC 2014, шаги инцидентов Rabobank). В журнале 466 737 событий и 46 616 инцидентов. Колонки: `Incident ID`, `DateStamp`, `IncidentActivity_Number`, `IncidentActivity_Type`, `Assignment Group`.

## Запуск

Из каталога `casual_ml`:

```powershell
docker compose up --build -d
docker compose run --rm worker python -m causal.train
docker compose exec airflow airflow dags trigger build_mart
```

Первая команда поднимает сервисы. Вторая один раз обучает до пяти частых этапов и пишет `artifacts/summary.json` и `artifacts/models/`. Третья команда загружает витрину и карточки моделей в PostgreSQL.

| Сервис | Адрес | Вход |
|---|---|---|
| Интерфейс | http://localhost:8501 | без пароля |
| Airflow | http://localhost:8080 | пользователь `admin`, пароль ниже |
| Grafana | http://localhost:3000 | `admin` / `admin` |
| RabbitMQ | http://localhost:15672 | `causal` / `causal` |


В интерфейсе выберите этап и нажмите «Проверить гипотезу». Строка появится в истории. На дашборде Grafana Causal ML видны число оценок, время ответа, доля подтверждённых и график эффекта.
