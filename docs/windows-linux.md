# Windows and Linux

The launcher targets macOS. Other platforms need their own checks for filesystem isolation, credential storage, background process management, Python environment paths and QUIC connectivity. The Worker can be reused. No Windows, WSL or Linux setup has been verified.

## Windows и Linux

Worker, протокол MCP, Cloudflare Access и `workers.dev` не зависят от ОС. Локальный изолированный запуск и консольная утилита этого комплекта проверялись только для macOS. Репозиторий не заявляет поддержку Windows или Linux.

| Платформа | Что потребуется проверить отдельно |
| --- | --- |
| Windows или WSL | Установка Python и Codex CLI, поддерживаемая песочница Codex, отдельное хранилище ключей, способ управления фоновыми процессами, путь виртуального окружения и QUIC в выбранном окружении. Для нативного Python путь к интерпретатору обычно `.venv\Scripts\python.exe`. |
| Linux | Установка официального пакета `cloudflared`, Python и Codex CLI, применяемый механизм изоляции, хранение ключей и пользовательский сервис с остановкой обоих дочерних процессов. Путь интерпретатора обычно `.venv/bin/python`. |

Перед запуском на другой ОС замените проверку macOS на проверку ограничений соответствующей платформы и проведите сквозной тест с синтетическими данными. Для обычной работы всё равно нужны доступные `cloudflared` и MCP. [Платформы и разрешения Codex](https://learn.chatgpt.com/docs/permissions) · [Установка Cloudflare Tunnel](https://developers.cloudflare.com/tunnel/get-started/)
