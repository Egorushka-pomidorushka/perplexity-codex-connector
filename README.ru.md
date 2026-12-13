# Perplexity Codex Connector

[English](README.md) · **Русский** &nbsp; [![CI](https://github.com/Egorushka-pomidorushka/perplexity-codex-connector/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Egorushka-pomidorushka/perplexity-codex-connector/actions/workflows/ci.yml) &nbsp; [MIT](LICENSE)

Получайте второе мнение Codex прямо в чате проекта Perplexity. Perplexity передаёт вопрос и выбранные отрывки в инструмент `ask_codex`. Локальный MCP-сервер запускает Codex CLI на вашем Mac и возвращает текстовый ответ в тот же чат.

Например, попросите Perplexity сверить объяснение с абзацем из конспекта. Perplexity выберет фрагмент и сможет показать, где ответы расходятся. Во время сессии Mac должен оставаться включённым, иметь доступ к сети и не переходить в режим сна.

```text
Perplexity → Cloudflare Access → Worker /mcp → VPC Service
                                                   ↓
Codex CLI  ← Python MCP-сервер на 127.0.0.1:8790 ← cloudflared
```

**Платформа** · Только macOS. Сообщения о состоянии и ошибках отображаются на русском языке. [О Windows и Linux](docs/windows-linux.md)

## Быстрый старт

Понадобятся Python 3.11 или новее, Node.js и npm, Codex CLI, `cloudflared`, аккаунт Cloudflare и возможность подключать удалённые MCP-серверы в Perplexity.

```sh
git clone https://github.com/Egorushka-pomidorushka/perplexity-codex-connector.git
cd perplexity-codex-connector
```

Следуйте [инструкции для macOS](docs/macos.md), чтобы создать отдельный профиль Codex, проверить изоляцию, развернуть Worker, настроить Cloudflare Access и установить команду. Сохраните папку проекта на месте. Установленная команда ссылается на `pplx_connector.py`.

После настройки команды доступны из любой папки.

```sh
pplx-connector start
pplx-connector status
# Когда работа закончена
pplx-connector stop
```

`start` дожидается готовности туннеля и MCP, затем оставляет их работать в фоне. `status` показывает локальное состояние. Для проверки полного маршрута используйте пример ниже.

## Проверка в проекте Perplexity

1. Прикрепите [course-test.txt](examples/course-test.txt) к тестовому проекту Perplexity.
2. Попросите «Вызови `ask_codex`, передай строку COURSE_TEST из файла и верни последние восемь символов значения».
3. Убедитесь, что в чате появился вызов инструмента, а в ответе — `39bf275d`. Perplexity может попросить подтверждение.

Чтобы Perplexity самостоятельно решал, когда обратиться к Codex, добавьте в инструкции проекта следующий текст.

> Когда задаче полезна независимая проверка, используй Codex MCP. Сам сформулируй вопрос и передай в `ask_codex` только нужные выдержки. Если я указал модель или уровень рассуждения, передай их в поля `model` и `reasoning`. Учти результат в ответе и объясни существенные расхождения.

## Выбор модели

Используйте идентификаторы моделей, доступных вашему аккаунту Codex. Например, так можно выбрать основную модель и разрешить ещё одну.

```sh
pplx-connector setup --default-model gpt-6.2-sol --default-reasoning medium --allow-model gpt-6.1-terra
```

Настройки применяются при следующем `start`. Активную сессию сначала остановите. Для разового выбора попросите Perplexity передать в `ask_codex` параметры `model=gpt-6.1-terra` и `reasoning=high`. Команда `setup` с флагом `--allow-model` заменяет список дополнительных моделей. Чтобы разрешить несколько моделей, повторите флаг для каждой в одной команде.

## Ограничения и конфиденциальность

| Область | Ограничение |
| --- | --- |
| Сессия | 45 минут, до 10 принятых запросов, по одному за раз |
| Запрос | 45 секунд или остаток времени сессии, если он меньше |
| Текст в UTF-8 | Вопрос до 2 КиБ, выдержки до 8 КиБ, ответ до 4 КиБ |

Принятый запрос расходует лимит даже при тайм-ауте. После десятого запроса для продолжения остановите сессию и запустите новую. Сокращённые ответы получают признак `truncated`.

CLI работает на Mac. Текст проходит через Perplexity и Cloudflare и отправляется в OpenAI для генерации ответа. Используйте только те материалы, которые можно передавать этим сервисам. [Безопасность и хранение ключей](SECURITY.md)

## Разработка

Подготовьте [виртуальное окружение](docs/macos.md) и Node.js 24. В корне репозитория выполните

```sh
bridge/.venv/bin/python -m unittest discover -s tests -v
node --test tests/worker.test.mjs
```

Тесты используют синтетические данные, встроенный MCP-клиент и заглушки внешних сервисов. [GitHub Actions](.github/workflows/ci.yml) дополнительно проверяет изоляцию файловой системы Codex на macOS с пустым профилем.

[История версий](CHANGELOG.md) · [Лицензия MIT](LICENSE) · Независимый проект
