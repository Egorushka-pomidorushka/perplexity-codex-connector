# Установка на Windows

[English](windows.en.md) · **Русский** · [README](../README.ru.md)

## 1. Выберите способ запуска

- **Windows 11 с MXC**. Можно использовать PowerShell и нативный запуск. MXC — компонент изоляции Windows. Его наличие зависит от сборки ОС и политики устройства. Проверка ниже обязательна.
- **Windows 10 или Windows 11 без MXC**. Используйте [WSL 2 и Linux](linux.md). Если WSL ещё нет, в PowerShell от имени администратора выполните `wsl --install -d Ubuntu`, перезагрузитесь, откройте Ubuntu и создайте пользователя. Проверьте версию через `wsl -l -v` в PowerShell. Дальше все программы, включая cloudflared, установите внутри Ubuntu.

[Проверка совместимости MXC](https://learn.chatgpt.com/docs/windows/windows-sandbox) · [Установка WSL](https://learn.microsoft.com/windows/wsl/install)

## 2. Подготовьте PowerShell для нативного запуска

Установите [Git](https://git-scm.com/downloads/win), [Python 3.11+](https://www.python.org/downloads/windows/) с командой `py`, [Node.js LTS](https://nodejs.org/) и [cloudflared](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/). Если скачали отдельный файл, переименуйте его в `cloudflared.exe`, положите в постоянную папку и добавьте папку в пользовательскую переменную Path. Откройте новое окно PowerShell без прав администратора.

```powershell
py -3 --version
git --version
cloudflared.exe --version
npm.cmd install -g @openai/codex@0.177.3
codex.cmd --version
```

## 3. Проверьте изоляцию

Выберите папку вне OneDrive и других облачных дисков. Команда входа создаст отдельный профиль. Если проект уже скачан, перейдите в него и начните с `py -3 -m venv`.

```powershell
git clone https://github.com/Egorushka-pomidorushka/perplexity-codex-connector.git
cd perplexity-codex-connector
py -3 -m venv bridge\.venv
.\bridge\.venv\Scripts\python.exe -m pip install -r bridge\requirements.txt
$env:CODEX_HOME = Join-Path $PWD 'bridge\codex-home'
codex.cmd login
.\bridge\.venv\Scripts\python.exe bridge\pplx_codex_text_bridge.py --codex-home "$env:CODEX_HOME" --check-sandbox
```

Дождитесь сообщения «Проверка изоляции Codex пройдена». При ошибке MXC переходите к [WSL 2](linux.md). Профиль с общим доступом к диску для этого проекта не подходит.

## 4. Установите команду

```powershell
.\bridge\.venv\Scripts\python.exe pplx_connector.py install
```

Установка добавляет папку `bin` этого проекта в Path текущего пользователя. Закройте PowerShell, откройте новое окно и проверьте `pplx-connector status`. Если Path ещё не обновился, запустите `.\bin\pplx-connector.cmd status` из корня проекта. Вернитесь в папку проекта перед настройкой Worker.

Ключи шифруются Windows DPAPI для вашей учётной записи в `%LOCALAPPDATA%\pplx-codex`. Выбор `start --prompt` оставляет ключи только на время сессии. Не переносите папку проекта после установки.

**Дальше** · [Настройка Cloudflare и Perplexity по шагам](cloudflare.md). Начните с шага 1. Если Worker и доступ уже настроены, переходите к шагу 6 и используйте существующие ключи.
