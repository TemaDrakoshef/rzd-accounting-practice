# РЖД Учет

Настольное приложение для учета инструктажей, технической учебы и аттестаций
сотрудников. Проект разработан для производственной практики.

## Возможности

- Журнал мероприятий и индивидуальных результатов.
- Поиск сотрудников и мероприятий, фильтрация по результатам.
- Контроль прохождения обязательных инструктажей за смену.
- Формирование отчетов за выбранный период с экспортом в PDF.
- Разграничение прав доступа на уровне MySQL.

Стек: Python, CustomTkinter, SQLAlchemy, MySQL, ReportLab.

## Запуск

Для запуска в Windows понадобятся Python 3.10+ и Docker Desktop.
Все команды выполняются в корне репозитория в PowerShell.

1. Создайте локальный файл конфигурации.

   ```powershell
   Copy-Item .env.example .env
   ```

   Укажите в `.env` разные надежные пароли для
   `RZD_MYSQL_ROOT_PASSWORD` и `RZD_MYSQL_PASSWORD`.

2. Запустите MySQL и phpMyAdmin.

   ```powershell
   docker compose up -d --wait
   ```

   При первом запуске база будет создана и заполнена демонстрационными данными.

3. Установите зависимости и создайте учетные записи.

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe provision_demo.py
   ```

4. Запустите приложение.

   ```powershell
   .\.venv\Scripts\python.exe main.py
   ```

## Учетные записи

| Логин | Роль |
| --- | --- |
| `rzd_demo_observer` | Наблюдатель |
| `rzd_demo_registrar` | Регистратор |
| `rzd_demo_admin` | Администратор данных |

Пароли создаются локально при запуске `provision_demo.py` и сохраняются
в файле `demo_accounts.json`.

MySQL доступен по адресу `127.0.0.1:3307`, phpMyAdmin — по адресу
[localhost:8085](http://localhost:8085/). Если порты заняты, их можно
изменить в текущей сессии PowerShell перед запуском Docker и приложения:

```powershell
$env:RZD_DB_PORT = "3308"
$env:RZD_PMA_PORT = "8086"
```

Чтобы остановить сервисы, выполните `docker compose down`.
Данные в томе MySQL сохраняются.

## Структура проекта

- `src/` — модули приложения.
- `sql/` — создание базы, демонстрационные данные, процедуры, триггеры,
  примеры запросов и настройки прав.
- `main.py` — запуск приложения.
- `provision_demo.py` — создание демонстрационных учетных записей.
- `compose.yaml` — конфигурация MySQL и phpMyAdmin.
- `.env.example` — шаблон локальной конфигурации.
