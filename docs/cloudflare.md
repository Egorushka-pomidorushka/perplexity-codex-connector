# Настройка Cloudflare и Perplexity с нуля

[English](cloudflare.en.md) · **Русский** · [К началу проекта](../README.ru.md)

Сначала подготовьте компьютер по инструкции для [Windows](windows.md), [Linux или WSL 2](linux.md) либо [macOS](macos.md). Дальше шаги одинаковые. Откройте браузер и терминал в папке проекта, где лежит `pplx_connector.py`. Если коннектор уже работает, завершите сессию командой `pplx-connector stop` перед изменением настроек.

Вам понадобится один аккаунт Cloudflare. Покупать домен не нужно. Если прямые ссылки открывают выбор аккаунта, каждый раз выбирайте один и тот же. Названия кнопок ниже приведены для английского интерфейса.

**Маршрут по панели** · [Туннель](https://dash.cloudflare.com/?to=/:account/workers/vpc/tunnels) → [VPC Service](https://dash.cloudflare.com/?to=/:account/workers/vpc) → [Worker](https://dash.cloudflare.com/?to=/:account/workers-and-pages) → [Service Tokens](https://one.dash.cloudflare.com/?to=/:account/access/service-auth/service-tokens) → защита Worker → Perplexity.

## Что куда копировать

Заранее откройте менеджер паролей. Создайте отдельные записи для секретов. Не отправляйте их в чат, GitHub или скриншоты.

| Что получите | Где использовать |
| --- | --- |
| Tunnel token | Первый скрытый запрос `pplx-connector setup` |
| Service ID сервиса VPC | Поле `service_id` в `worker/wrangler.toml` |
| Адрес Worker с `/mcp` | URL сервера в Perplexity |
| Client ID и Client Secret | Пара полей Cloudflare Access в Perplexity |
| API Key MCP, который создадите сами | Второй скрытый запрос `setup` и поле API Key в Perplexity |

## 1. Создайте туннель к компьютеру

1. Войдите в [Cloudflare](https://dash.cloudflare.com/). Откройте [Workers VPC → Tunnels](https://dash.cloudflare.com/?to=/:account/workers/vpc/tunnels). Другой вход — [Networking → Tunnels](https://dash.cloudflare.com/?to=/:account/tunnels).
2. Нажмите **Create** или **Create tunnel**. Если предложат выбор типа, используйте **Cloudflared** и управление через Cloudflare. Введите имя `pplx-computer` и нажмите **Save tunnel**.
3. На экране подключения выберите свою ОС. Если перед вами команда установки службы, оставьте её невыполненной. Программа `cloudflared` уже установлена, её будет запускать коннектор.
4. Вернитесь в **Networking → Tunnels → pplx-computer → Overview**. В карточке **Tunnel token** скопируйте значение. Если видна только команда, скопируйте длинный токен после `--token` или `service install` без кавычек, пробелов и самой команды. Сохраните как **Tunnel token**.

**Проверка.** Туннель есть в списке. До запуска статус может быть **Inactive** или **Down**. Публичный hostname и правила маршрутизации для сайта создавать не нужно.

## 2. Укажите адрес локального сервера

Откройте [Workers VPC](https://dash.cloudflare.com/?to=/:account/workers/vpc), вкладку **VPC Services**. Нажмите **Create**. Заполните форму.

| Поле | Что выбрать или ввести |
| --- | --- |
| Service name | `pplx-local` |
| Type | `HTTP` |
| Tunnel | `pplx-computer` из шага 1 |
| Host or IP address | `127.0.0.1` без `http://`, порта и `/mcp` |
| Ports | **Provide port values**, HTTP port `8790`. HTTPS не требуется |
| DNS Resolver | **Use tunnel as resolver** |

Нажмите **Create service**. Откройте `pplx-local` и скопируйте **Service ID**. Идентификатор туннеля выглядит похоже, поэтому сверяйте подпись поля. Если нет кнопки создания, проверьте аккаунт и роль **Connectivity Directory Admin**.

## 3. Опубликуйте Worker

Worker принимает запросы на адресе `workers.dev` и пересылает их в созданный сервис. В терминале из корня проекта выполните команды для своей системы. Если `worker/wrangler.toml` уже есть, пропустите копирование, чтобы сохранить свои настройки.

**Windows PowerShell**

```powershell
Copy-Item worker/wrangler.toml.example worker/wrangler.toml
notepad worker/wrangler.toml
```

**macOS, Linux, WSL**

```sh
cp worker/wrangler.toml.example worker/wrangler.toml
nano worker/wrangler.toml
```

Замените нулевой UUID справа от `service_id =` на **Service ID** из шага 2, сохранив кавычки. Выберите свободное имя в строке `name`, например `pplx-codex-demo`. Оставьте `binding = "MCP_MAC"` на всех ОС. Это имя используется в коде Worker. Сохраните файл. В nano нажмите Ctrl+O, Enter, Ctrl+X.

В том же терминале запустите команды по очереди. В PowerShell используйте `npx.cmd` вместо `npx`, если запуск скриптов запрещён.

```sh
cd worker
npx wrangler login
npx wrangler whoami
npx wrangler deploy
cd ..
```

В браузере подтвердите вход. Проверьте аккаунт в выводе `whoami` перед публикацией. Если Wrangler сообщает о замене чужого Worker, остановитесь и выберите свободное имя. При первом запуске выберите свободный поддомен `workers.dev`, если появится такой запрос.

**Проверка.** В выводе `deploy` найдите HTTPS-адрес. Он также виден в [Workers & Pages](https://dash.cloudflare.com/?to=/:account/workers-and-pages) → ваш Worker. Если адрес выглядит как `https://pplx-codex-demo.example.workers.dev`, в Perplexity понадобится `https://pplx-codex-demo.example.workers.dev/mcp`. Подставьте свой адрес. Пока не запускайте коннектор.

## 4. Создайте пропуск для Perplexity

1. В [панели Cloudflare](https://dash.cloudflare.com/) выберите **Zero Trust**. При первом входе задайте имя команды и завершите [начальную настройку](https://developers.cloudflare.com/cloudflare-one/setup/). Если предлагаются тарифы, проверьте выбранный план перед подтверждением.
2. Перейдите в **Access controls → Service credentials → [Service Tokens](https://one.dash.cloudflare.com/?to=/:account/access/service-auth/service-tokens)**.
3. Нажмите **Create Service Token**, задайте имя `perplexity-client` и выберите срок действия. Нажмите **Generate token**.
4. Сохраните отдельно **Client ID** и **Client Secret**. Скопируйте только значения полей. После закрытия окна секрет может быть недоступен. Отметьте дату истечения.

## 5. Разрешите вход только с этим пропуском

1. В **Zero Trust → Access controls → Policies** нажмите **Add a policy**.
2. Введите имя `pplx-only`, выберите **Action → Service Auth**. В разделе **Include** укажите **Selector → Service Token** и **Value → perplexity-client**. Нажмите **Save**.
3. Вернитесь в основную панель [Workers & Pages](https://dash.cloudflare.com/?to=/:account/workers-and-pages). Откройте именно ваш Worker из шага 3, вкладку **Access**. Выберите **Protect this Worker behind Access**. Кнопка **Protect all Workers** затронет другие проекты.
4. Выберите **All traffic** для защиты рабочего адреса. В **Authentication policy** подключите существующую политику `pplx-only`. Проверьте, что нет других разрешающих правил или **Bypass**. Нажмите **Apply Access**.
5. Если вкладки **Access** нет, проверьте подключение Zero Trust. Для интерфейса с настройкой по адресу откройте **Settings → Domains & Routes → …** у `workers.dev` и включите **Cloudflare Access**. Затем в **Zero Trust → Access controls → Applications** откройте приложение этого адреса, **Edit → Policies**, назначьте `pplx-only` вместо стандартного разрешения и сохраните. Используйте один способ защиты.

**Проверка до запуска.** Откройте свой адрес с `/mcp` в приватном окне. При политике Service Auth без токена ожидается отказ, обычно **403**. Для проверки кода в терминале замените адрес примера своим. В Windows используйте `curl.exe`.

```sh
curl -i https://pplx-codex-demo.example.workers.dev/mcp
```

Если открывается форма входа, проверьте **Service Auth**. Ответ MCP, ошибка соединения с туннелем или **5xx** не подтверждают защиту. Сначала проверьте домен, охват **All traffic** и политику.

## 6. Создайте отдельный ключ MCP и запустите коннектор

В приватном терминале выполните одну команду. Она выведет 64 случайных шестнадцатеричных символа. Сохраните строку в менеджере паролей как **API Key MCP**. Не показывайте экран во время настройки.

- Windows — `py -3 -c "import secrets; print(secrets.token_hex(32))"`
- macOS, Linux и WSL — `python3 -c "import secrets; print(secrets.token_hex(32))"`

Если в новом терминале команда пока недоступна, вернитесь к разделу установки для своей ОС. Для обычной установки выполните

```sh
pplx-connector setup
pplx-connector start
pplx-connector status
```

В первом запросе вставьте **Tunnel token** из шага 1. Во втором — **API Key MCP**. При вводе символы скрыты. Если не хотите сохранять ключи на компьютере, вместо `setup` и `start` используйте `pplx-connector start --prompt` при каждой сессии.

**Проверка.** Статус показывает «Работает». В панели туннеля появится подключение. Команда `curl -i http://127.0.0.1:8790/mcp` на этом компьютере без ключа должна вернуть **401**. В Windows используйте `curl.exe`.

## 7. Добавьте коннектор в Perplexity

В веб-версии Perplexity откройте **Plugins → Add custom → Add MCP connector → Remote**. Если интерфейс изменился, см. [инструкцию Perplexity](https://www.perplexity.ai/help-center/en/articles/13915507-adding-custom-remote-connectors).

| Поле | Значение |
| --- | --- |
| Name | `Codex` |
| Server URL | Адрес вашего Worker с `https://` и одним `/mcp` в конце |
| Transport | **Streamable HTTP** |
| Authentication → API Key | Ключ из шага 6 без префикса `Bearer` |
| Network access → Cloudflare Access | **Client ID** и **Client Secret** из шага 4 |

Сохраните подключение и включите его в чате. Прикрепите [тестовый файл](../examples/course-test.txt) и попросите «Вызови ask_codex и узнай последние восемь символов значения COURSE_TEST из файла». Убедитесь, что виден вызов инструмента и получен ответ `39bf275d`. После проверки выполните `pplx-connector stop`.

## Если что-то пошло не так

| Симптом | Что проверить |
| --- | --- |
| Нет туннеля в списке VPC | Совпадают ли аккаунты Cloudflare в шагах 1 и 2 |
| QUIC не готов | Токен туннеля, доступность исходящего UDP 7844, отсутствие второй копии службы cloudflared |
| Perplexity получает 403 | Срок действия и оба поля Service Token, правило Include и привязку политики к Worker |
| Perplexity получает 401 | Совпадает ли ключ MCP на компьютере и в Perplexity. Для замены используйте `setup --replace-keys` и обновите ключ в обоих местах |
| 404 | Адрес Worker и точный путь `/mcp` без завершающего слеша |
| 5xx, нет соединения | Проверьте `status`, HTTP-порт 8790, Service ID и повторную публикацию после изменения TOML |
| Заменили токен туннеля | Выполните `pplx-connector stop`, `pplx-connector setup --replace-tunnel-token` и `pplx-connector start` |

[Workers VPC](https://developers.cloudflare.com/workers-vpc/get-started/) · [Токены туннеля](https://developers.cloudflare.com/tunnel/reference/tunnel-tokens/) · [Service Tokens](https://developers.cloudflare.com/cloudflare-one/access-controls/service-credentials/service-tokens/) · [Политики](https://developers.cloudflare.com/cloudflare-one/access-controls/policies/policy-management/) · [Защита Worker](https://developers.cloudflare.com/workers/configuration/cloudflare-access/)
