# Блогикум

Веб-приложение для публикации записей и комментариев на Python 3.12 и Django 5.1.1.

## Возможности

- Главная страница, страницы категорий и отдельных публикаций, страницы «О проекте» и «Правила».
- Модели публикаций, категорий, местоположений и комментариев, миграции и русскоязычная админка.
- Регистрация, вход и выход, изменение и восстановление пароля, профили с редактированием собственных данных.
- Создание, редактирование и удаление собственных публикаций, загрузка изображений и отложенные публикации.
- Комментарии с редактированием и удалением только их авторами, подсчёт комментариев в списках публикаций.
- Пагинация по 10 публикаций на главной, в категории и профиле.
- Скрытые и отложенные публикации доступны своему автору; остальным посетителям показываются только опубликованные записи в опубликованных категориях.
- Подтверждение удаления без удаления по GET-запросу, защита CSRF и страницы ошибок 403 CSRF, 404 и 500.
- Файловый почтовый бэкенд: письма сохраняются в `blogicum/sent_emails/`.

## Локальный запуск

Установите Python 3.12 и выполните в PowerShell из папки с `requirements.txt`:

```powershell
py -3.12 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe blogicum\manage.py migrate
.\venv\Scripts\python.exe blogicum\manage.py runserver
```

Сайт открывается по адресу [127.0.0.1:8000](http://127.0.0.1:8000/). Остановка сервера - `Ctrl+C`.

При необходимости загрузите демонстрационные данные в новую базу:

```powershell
.\venv\Scripts\python.exe blogicum\manage.py loaddata db.json
```

Для управления категориями и местоположениями создайте администратора:

```powershell
.\venv\Scripts\python.exe blogicum\manage.py createsuperuser
```

Затем войдите в [админку](http://127.0.0.1:8000/admin/). Обычного пользователя можно создать на [странице регистрации](http://127.0.0.1:8000/auth/registration/).

## Проверки

```powershell
.\venv\Scripts\python.exe -m pytest
.\venv\Scripts\python.exe blogicum\manage.py test blog
.\venv\Scripts\python.exe -m flake8 blogicum
.\venv\Scripts\python.exe blogicum\manage.py check
.\venv\Scripts\python.exe blogicum\manage.py makemigrations --check --dry-run
```
