"""Russian translations of the UI strings (English source text -> Russian).

Completeness is enforced by tests/test_i18n.py: every string passed to ``tr()``
and every displayed enum/category/page title must have an entry here.
"""

from __future__ import annotations

RU: dict[str, str] = {
    # ------------------------------------------------------------ navigation
    "Dashboard": "Главная",
    "All Items": "Все записи",
    "Categories": "Категории",
    "Duplicates": "Дубликаты",
    "Passkeys": "Ключи доступа",
    "Rename": "Переименование",
    "Review Changes": "Проверка изменений",
    "Settings": "Настройки",
    "Smart Rename": "Умное переименование",
    "Your data stays\non your device": "Ваши данные остаются\nна этом устройстве",
    "No internet required": "Интернет не нужен",
    "Ready · offline": "Готово · офлайн",
    # ------------------------------------------------------------ item types
    "Login": "Логин",
    "Secure Note": "Защищённая заметка",
    "Card": "Карта",
    "Identity": "Личные данные",
    "SSH Key": "SSH-ключ",
    "Unknown": "Неизвестно",
    "Login Items": "Логины",
    "Secure Notes": "Заметки",
    "Cards": "Карты",
    "Identities": "Личные данные",
    "Others": "Другое",
    # ------------------------------------------------------------ categories
    "Social Media": "Соцсети",
    "Email": "Почта",
    "Finance": "Финансы",
    "Shopping": "Покупки",
    "Work & Business": "Работа и бизнес",
    "Developer Tools": "Разработка",
    "Entertainment": "Развлечения",
    "Communication": "Общение",
    "Government": "Госуслуги",
    "Education": "Образование",
    "Cloud Storage": "Облачные хранилища",
    "Software & Services": "Программы и сервисы",
    "Other": "Прочее",
    "Uncategorized": "Без категории",
    # ------------------------------------------------------------ actions / statuses
    "Move to Folder": "Перемещение в папку",
    "Change Category": "Смена категории",
    "Delete": "Удаление",
    "Pending": "Ожидает",
    "Approved": "Одобрено",
    "Rejected": "Отклонено",
    "Not queued": "Не в очереди",
    "Marked for deletion": "Помечено к удалению",
    "Change proposed": "Предложено изменение",
    "Passkey": "Ключ доступа",
    "Duplicate": "Дубликат",
    "Suggestion": "Предложение",
    "OK": "OK",
    "Complete": "Полный",
    "Incomplete": "Неполный",
    "Incomplete: missing {fields}": "Неполный: нет {fields}",
    "Exact": "Точный",
    "Likely": "Вероятный",
    "Similar name": "Похожее имя",
    "Manual": "Вручную",
    "Manual ({status})": "Вручную ({status})",
    # ------------------------------------------------------------ page titles
    "Load an unencrypted Bitwarden JSON export. Nothing leaves this device.": (
        "Загрузите незашифрованный JSON-экспорт Bitwarden. Данные не покидают это устройство."
    ),
    "Search, filter and inspect every item. Passwords are never displayed.": (
        "Поиск, фильтры и просмотр всех записей. Пароли никогда не показываются."
    ),
    "Smart categories from domains, names and folders. Uncertain matches stay suggestions "
    "until you queue and approve them.": (
        "Умные категории по доменам, названиям и папкам. Неуверенные совпадения остаются "
        "предложениями, пока вы их не отправите на проверку и не одобрите."
    ),
    "Exact, likely and similar entries compared by website, username and name. "
    "Passwords are never compared or shown.": (
        "Точные, вероятные и похожие записи сравниваются по сайту, имени пользователя и "
        "названию. Пароли никогда не сравниваются и не показываются."
    ),
    "Passkeys are listed separately from ordinary logins. Their data is never changed.": (
        "Ключи доступа показаны отдельно от обычных логинов. Их данные никогда не изменяются."
    ),
    "Standardised names generated from brands and websites. Double-click a suggestion to "
    "edit it. Nothing is renamed without approval.": (
        "Единообразные названия по брендам и сайтам. Дважды щёлкните предложение, чтобы "
        "изменить его. Ничего не переименовывается без одобрения."
    ),
    "Every proposal must be approved before it is written to the export. Rejected and "
    "pending changes are never applied.": (
        "Каждое предложение нужно одобрить, прежде чем оно попадёт в экспорт. Отклонённые "
        "и ожидающие изменения никогда не применяются."
    ),
    "Analysis thresholds, export behaviour and privacy information.": (
        "Пороги анализа, параметры экспорта и сведения о конфиденциальности."
    ),
    # ------------------------------------------------------------ dashboard
    "Bitwarden Organizer": "Bitwarden Organizer",
    "Organize. Clean. Stay Secure.": "Упорядочьте. Очистите. Оставайтесь в безопасности.",
    "Import JSON": "Импорт JSON",
    "Export": "Экспорт",
    "Import": "Импорт",
    "Export Results": "Экспорт результатов",
    "Total Items": "Всего записей",
    "Processing Overview": "Обзор обработки",
    "Quick Actions": "Быстрые действия",
    "Recent Activity": "Последние действия",
    "Local Security Status": "Локальная безопасность",
    "View all": "Все",
    "Show less": "Меньше",
    "Organize by category": "По категориям",
    "Find duplicate entries": "Найти повторы",
    "View passkeys": "Просмотр",
    "Approve suggestions": "Одобрить",
    "Customize options": "Параметры",
    "Check Duplicates": "Дубликаты",
    "Manage Passkeys": "Ключи доступа",
    "Open Settings": "Настройки",
    "View Categories": "Категории",
    "Offline processing": "Офлайн-обработка",
    "No network calls, telemetry or analytics": "Без сетевых запросов, телеметрии и аналитики",
    "Read-only source": "Исходный файл только для чтения",
    "The original export file is never modified": "Исходный файл экспорта никогда не изменяется",
    "No secret logging": "Секреты не записываются в журнал",
    "Passwords, TOTP and keys are never logged": "Пароли, TOTP и ключи никогда не попадают в журнал",
    "Approval required": "Требуется одобрение",
    "Only approved changes are exported": "Экспортируются только одобренные изменения",
    "Import a vault to begin": "Импортируйте хранилище, чтобы начать",
    "Ready to organize!": "Готово к упорядочиванию!",
    "Review the suggested changes and export your organized vault.": (
        "Проверьте предложенные изменения и экспортируйте упорядоченное хранилище."
    ),
    "Approve or reject proposed changes before exporting.": (
        "Одобрите или отклоните предложенные изменения перед экспортом."
    ),
    "Changes awaiting review: {n}": "Изменений на проверке: {n}",
    "Approved changes ready to export: {n}.": "Одобренных изменений готово к экспорту: {n}.",
    "Source file opened read-only: {p}": "Исходный файл открыт только для чтения: {p}",
    "No source file opened.": "Исходный файл не открыт.",
    "No activity yet. Import a Bitwarden JSON export to begin.": (
        "Действий пока нет. Импортируйте JSON-экспорт Bitwarden, чтобы начать."
    ),
    "{a} passkeys in {b} items": "Ключей доступа: {a} в записях: {b}",
    "{a} items in {b} groups": "Записей: {a} в группах: {b}",
    "just now": "только что",
    "{n} min ago": "{n} мин назад",
    "{n} h ago": "{n} ч назад",
    "Import an unencrypted Bitwarden JSON export to get started.\n"
    "Everything is processed locally on this device.": (
        "Импортируйте незашифрованный JSON-экспорт Bitwarden, чтобы начать.\n"
        "Всё обрабатывается локально на этом устройстве."
    ),
    # ------------------------------------------------------------ tables / common
    "Name": "Название",
    "Type": "Тип",
    "Username": "Имя пользователя",
    "User": "Пользователь",
    "Website": "Сайт",
    "Websites": "Сайты",
    "Folder": "Папка",
    "Category": "Категория",
    "Confidence": "Уверенность",
    "Status": "Статус",
    "State": "Состояние",
    "Item": "Запись",
    "Items": "Записи",
    "Action": "Действие",
    "Source": "Источник",
    "Reason": "Причина",
    "Created": "Создан",
    "Algorithm": "Алгоритм",
    "Discoverable": "Обнаруживаемый",
    "Relying party": "Сайт (RP)",
    "RP name": "Имя RP",
    "Password": "Пароль",
    "TOTP": "TOTP",
    "Notes": "Заметки",
    "Custom fields": "Доп. поля",
    "Attachments": "Вложения",
    "Revised": "Изменено",
    "Original Name": "Исходное название",
    "Suggested Name": "Предлагаемое название",
    "Original Value": "Исходное значение",
    "Proposed Value": "Новое значение",
    "Review": "Проверка",
    "(unnamed)": "(без названия)",
    "(item)": "(запись)",
    "None": "Нет",
    "Not available": "Недоступно",
    "•••••••• (hidden)": "•••••••• (скрыт)",
    "Configured (hidden)": "Настроен (скрыт)",
    "Present (hidden)": "Есть (скрыто)",
    "Has passkey": "Есть ключ доступа",
    "No Folder": "Без папки",
    "Select All": "Выбрать все",
    "Select None": "Снять выбор",
    "Yes": "Да",
    "No": "Нет",
    "Cancel": "Отмена",
    "Add": "Добавить",
    "Remove": "Убрать",
    "Undo": "Отменить",
    "Edit…": "Изменить…",
    " MiB": " МиБ",
    # ------------------------------------------------------------ all items
    "Search name, username, website, folder…": "Поиск по названию, пользователю, сайту, папке…",
    "All types": "Все типы",
    "All categories": "Все категории",
    "All folders": "Все папки",
    "Filter by {what}": "Фильтр: {what}",
    "{shown} of {total} items": "{shown} из {total} записей",
    "Select an item": "Выберите запись",
    "Propose Rename…": "Предложить переименование…",
    "Move to Folder…": "В папку…",
    "Change Category…": "Сменить категорию…",
    "Change Category of Selected…": "Категория выбранных…",
    "Delete item": "Удалить запись",
    "Propose rename": "Предложить переименование",
    "New name:": "Новое название:",
    "Move to folder": "Переместить в папку",
    "Folder (choose or type a new one):": "Папка (выберите или введите новую):",
    "Change category": "Сменить категорию",
    "Category:": "Категория:",
    "New category:": "Новая категория:",
    "Confirm delete proposal": "Подтверждение удаления",
    "Rename proposed": "Предложено переименование",
    "Category change proposed": "Предложена смена категории",
    "Deletion proposed": "Предложено удаление",
    "Proposals go to Review Changes and are applied only after approval.": (
        "Предложения попадают в «Проверку изменений» и применяются только после одобрения."
    ),
    "No selection": "Ничего не выбрано",
    "Select one or more items first.": "Сначала выберите одну или несколько записей.",
    "Organization exports use collections, not folders.": (
        "В экспортах организаций используются коллекции, а не папки."
    ),
    # ------------------------------------------------------------ categories page
    "Edit Rules": "Правила",
    "Edit category rules": "Правила категории",
    "New category": "Новая категория",
    "Delete category": "Удалить категорию",
    "Delete custom category": "Удалить свою категорию",
    "Name required": "Нужно название",
    "Please enter a category name.": "Введите название категории.",
    "A category named '{name}' already exists.": "Категория «{name}» уже существует.",
    "Website domains\n(one per line)": "Домены сайтов\n(по одному в строке)",
    "Keywords\n(one per line)": "Ключевые слова\n(по одному в строке)",
    "keyword (matched in item and folder names)": "ключевое слово (ищется в названиях записей и папок)",
    "Built-in category": "Встроенная категория",
    "Domains: {d}\nKeywords: {k}": "Домены: {d}\nКлючевые слова: {k}",
    "{name} — items: {n}": "{name} — записей: {n}",
    "{n} items → {c}": "Записей: {n} → {c}",
    "Show in All Items": "Показать в списке",
    "Queue Confident Suggestions": "Отправить уверенные на проверку",
    "Create review proposals for matches at or above the confidence threshold": (
        "Создать предложения для совпадений с уверенностью не ниже порога"
    ),
    "Rules use only domains, item names, usernames and folder names. Passwords are never "
    "used for categorisation.": (
        "Правила используют только домены, названия записей, имена пользователей и папки. "
        "Пароли никогда не используются для распределения по категориям."
    ),
    "Smart category ({p})": "Умная категория ({p})",
    "Proposals added: {n}": "Добавлено предложений: {n}",
    "Category proposals added to Review Changes: {n}.": (
        "Предложений категорий добавлено в «Проверку изменений»: {n}."
    ),
    "Category suggestions queued": "Категории отправлены на проверку",
    "Nothing to propose": "Нечего предлагать",
    "Delete the custom category '{name}'? Its rules will be removed. Vault items are not affected.": (
        "Удалить категорию «{name}»? Её правила будут удалены. Записи хранилища не изменятся."
    ),
    # ------------------------------------------------------------ duplicates
    "All groups": "Все группы",
    "Expand All": "Развернуть все",
    "Collapse All": "Свернуть все",
    "Mark Checked for Deletion…": "Пометить отмеченные к удалению…",
    "Nothing is ever deleted automatically. Checked items become Delete proposals that you "
    "must approve in Review Changes before export. The original file is never modified.": (
        "Ничего не удаляется автоматически. Отмеченные записи становятся предложениями на "
        "удаление, которые нужно одобрить в «Проверке изменений» перед экспортом. Исходный "
        "файл никогда не изменяется."
    ),
    "Group {id}  ·  {kind}  ·  {conf} confidence  ·  {reason}  ·  items: {n}": (
        "Группа {id}  ·  {kind}  ·  уверенность {conf}  ·  {reason}  ·  записей: {n}"
    ),
    "Delete: {status}": "Удаление: {status}",
    "{shown} of {total} groups · {items} items involved": "{shown} из {total} групп · записей: {items}",
    "Keep at least one": "Оставьте хотя бы одну",
    "{group}: leave at least one item unchecked to keep it.": (
        "{group}: оставьте хотя бы одну запись неотмеченной, чтобы сохранить её."
    ),
    "Propose deleting items: {n}?": "Предложить удаление записей: {n}?",
    "They will be removed from the exported file only after you approve the proposals in Review Changes.": (
        "Они будут исключены из экспортируемого файла только после одобрения предложений "
        "в «Проверке изменений»."
    ),
    "Warning: at least one checked item contains a passkey.": (
        "Внимание: как минимум одна отмеченная запись содержит ключ доступа."
    ),
    "Duplicate items marked: {n}": "Дубликатов помечено: {n}",
    "Duplicate detector": "Поиск дубликатов",
    "Duplicate name": "Совпадающее название",
    # ------------------------------------------------------------ passkeys
    "Vault items that contain at least one passkey": "Записи, содержащие хотя бы один ключ доступа",
    "Credential records that could not be identified as passkeys": (
        "Учётные данные, которые не удалось распознать как ключи доступа"
    ),
    "Detected passkeys": "Найденные ключи доступа",
    "Unknown credential records": "Нераспознанные учётные данные",
    "Bitwarden includes passkeys in unencrypted JSON exports under login.fido2Credentials. "
    "A passkey can only be restored by re-importing into Bitwarden if its private key "
    "(keyValue) is present. Records without a key value, or created by other managers, "
    "cannot be restored from this file. Some websites may also require you to register a "
    "new passkey after migration. Bitwarden Organizer never modifies passkey data: a passkey "
    "is only moved to another item when you approve a merge, and deleting an item that "
    "contains a passkey always shows a warning.": (
        "Bitwarden включает ключи доступа в незашифрованный JSON-экспорт в поле "
        "login.fido2Credentials. Ключ можно восстановить повторным импортом в Bitwarden "
        "только при наличии закрытого ключа (keyValue). Записи без значения ключа или "
        "созданные другими менеджерами паролей нельзя восстановить из этого файла. Некоторые "
        "сайты могут также потребовать зарегистрировать новый ключ доступа после переноса. "
        "Bitwarden Organizer никогда не изменяет данные ключей доступа: ключ переносится в "
        "другую запись только после одобренного объединения, а при удалении записи с ключом "
        "всегда показывается предупреждение."
    ),
    "Malformed fido2Credentials entry (not an object)": ("Повреждённая запись fido2Credentials (не объект)"),
    "fido2Credentials entry without credentialId, keyValue or rpId": (
        "Запись fido2Credentials без credentialId, keyValue и rpId"
    ),
    "Unknown item type ({t}); preserved unchanged": "Неизвестный тип записи ({t}); сохранён без изменений",
    "Name mentions a passkey but the export contains no passkey data": (
        "В названии упоминается ключ доступа, но в экспорте нет его данных"
    ),
    # ------------------------------------------------------------ rename
    "Queue Selected for Review": "Отправить выбранные на проверку",
    "Search suggestions…": "Поиск предложений…",
    "All confidence levels": "Любая уверенность",
    "High (≥ 90%)": "Высокая (≥ 90%)",
    "Medium (70–89%)": "Средняя (70–89%)",
    "Low (< 70%)": "Низкая (< 70%)",
    "Checked rows are pre-selected when confidence is at or above the threshold set in "
    "Settings. Queued renames appear in Review Changes as pending.": (
        "Строки отмечаются заранее, если уверенность не ниже порога из настроек. "
        "Отправленные переименования появляются в «Проверке изменений» как ожидающие."
    ),
    "{n} selected · {m} shown": "Выбрано: {n} · показано: {m}",
    "Invalid name": "Недопустимое название",
    "A name cannot be empty.": "Название не может быть пустым.",
    "Nothing selected": "Ничего не выбрано",
    "Check one or more suggestions first.": "Сначала отметьте одно или несколько предложений.",
    "Smart rename ({p})": "Умное переименование ({p})",
    "Renames queued": "Переименования отправлены на проверку",
    "Rename proposals added: {n}": "Добавлено предложений переименования: {n}",
    "Suggestions queued": "Предложения отправлены на проверку",
    "Recognised brand name": "Распознан бренд",
    "Derived from website domain": "По домену сайта",
    "Standardised capitalisation": "Единый регистр букв",
    # ------------------------------------------------------------ review
    "All statuses": "Все статусы",
    "All actions": "Все действия",
    "Approve Selected": "Одобрить выбранные",
    "Reject Selected": "Отклонить выбранные",
    "Undo the last review action": "Отменить последнее действие проверки",
    "Remove selected proposals": "Убрать выбранные предложения",
    "No proposals yet. Use Categories, Duplicates, Rename or All Items to propose changes.": (
        "Предложений пока нет. Используйте «Категории», «Дубликаты», «Переименование» или "
        "«Все записи», чтобы предложить изменения."
    ),
    "Approve deletions": "Одобрить удаление",
    "Deletions to approve: {n}. The items will be omitted from the exported file (the "
    "original file stays unchanged). Continue?": (
        "Удалений к одобрению: {n}. Эти записи не попадут в экспортируемый файл (исходный "
        "файл не изменится). Продолжить?"
    ),
    "Changes approved: {n}": "Одобрено изменений: {n}",
    "Changes rejected: {n}": "Отклонено изменений: {n}",
    "Proposals removed: {n}": "Убрано предложений: {n}",
    "Not editable": "Нельзя изменить",
    "Delete proposals cannot be edited; reject or remove them instead.": (
        "Предложения удаления нельзя изменить; отклоните или уберите их."
    ),
    "Edit category": "Изменить категорию",
    "Edit folder": "Изменить папку",
    "Folder:": "Папка:",
    "Edit proposal": "Изменить предложение",
    "Proposed value:": "Новое значение:",
    "Cannot edit": "Не удалось изменить",
    "Edited proposal (needs approval again)": "Предложение изменено (нужно одобрить заново)",
    "Undid last review action": "Последнее действие проверки отменено",
    "Review updated": "Проверка обновлена",
    # ------------------------------------------------------------ settings
    "Save Settings": "Сохранить настройки",
    "Analysis": "Анализ",
    "Category matches below this value stay suggestions": (
        "Совпадения категорий ниже этого значения остаются предложениями"
    ),
    "Name similarity required for 'Similar name' duplicates": (
        "Сходство названий для дубликатов «Похожее имя»"
    ),
    "Category confidence threshold": "Порог уверенности категорий",
    "Duplicate name similarity": "Сходство названий дубликатов",
    "Maximum import size": "Максимальный размер импорта",
    "Interface language": "Язык интерфейса",
    "The interface language changes after restarting the app.": (
        "Язык интерфейса изменится после перезапуска программы."
    ),
    "Apply approved category changes as Bitwarden folders": (
        "Применять одобренные категории как папки Bitwarden"
    ),
    "Bitwarden has no category field; folders are used instead.": (
        "В Bitwarden нет поля категории, поэтому используются папки."
    ),
    "Optional, e.g. 'Categories/' for nested folders": (
        "Необязательно, например «Категории/» для вложенных папок"
    ),
    "Write a summary report next to the export (_report.md)": (
        "Сохранять отчёт рядом с экспортом (_report.md)"
    ),
    "Category folder prefix": "Префикс папок категорий",
    "Custom categories and rules are edited on the Categories page.": (
        "Свои категории и правила настраиваются на странице «Категории»."
    ),
    "Open Categories": "Открыть категории",
    "Restore Default Categories": "Восстановить стандартные категории",
    "Privacy & Security": "Конфиденциальность и безопасность",
    "Fully offline: no network requests, telemetry, analytics or updates.": (
        "Полностью офлайн: без сетевых запросов, телеметрии, аналитики и обновлений."
    ),
    "The imported file is opened read-only and is never overwritten.": (
        "Импортированный файл открывается только для чтения и никогда не перезаписывается."
    ),
    "Passwords, TOTP secrets, notes and passkey keys are never displayed, logged or copied "
    "to the clipboard.": (
        "Пароли, секреты TOTP, заметки и ключи доступа никогда не показываются, не "
        "записываются в журнал и не копируются в буфер обмена."
    ),
    "Exports are written atomically and contain only approved changes.": (
        "Экспорт записывается атомарно и содержит только одобренные изменения."
    ),
    "About": "О программе",
    "Local-first organizer for Bitwarden JSON exports. Not affiliated with Bitwarden, Inc.": (
        "Локальный органайзер JSON-экспортов Bitwarden. Не связан с Bitwarden, Inc."
    ),
    "Reset to Defaults": "Сбросить настройки",
    "Settings file: {p}": "Файл настроек: {p}",
    "Restore categories": "Восстановить категории",
    "Replace all categories and rules with the defaults? Custom categories will be removed.": (
        "Заменить все категории и правила стандартными? Свои категории будут удалены."
    ),
    "Reset settings": "Сброс настроек",
    "Reset all settings, including categories, to defaults?": (
        "Сбросить все настройки, включая категории, к стандартным?"
    ),
    "Settings saved": "Настройки сохранены",
    # ------------------------------------------------------------ import / export
    "Import another file": "Импорт другого файла",
    "Importing a new file discards all current proposals. Continue?": (
        "Импорт нового файла удалит все текущие предложения. Продолжить?"
    ),
    "Import Bitwarden JSON export": "Импорт JSON-экспорта Bitwarden",
    "Bitwarden JSON export (*.json);;All files (*)": "JSON-экспорт Bitwarden (*.json);;Все файлы (*)",
    "Bitwarden JSON export (*.json)": "JSON-экспорт Bitwarden (*.json)",
    "Importing {name}…": "Импорт {name}…",
    "Items loaded: {n} · offline": "Загружено записей: {n} · офлайн",
    "Import failed": "Ошибка импорта",
    "Import warning": "Предупреждение импорта",
    "Import completed": "Импорт завершён",
    "Items loaded successfully: {n}": "Успешно загружено записей: {n}",
    "Passkey scan completed": "Проверка ключей доступа завершена",
    "Passkeys detected: {n}": "Найдено ключей доступа: {n}",
    "Duplicate scan completed": "Поиск дубликатов завершён",
    "Potential duplicate groups found: {n}": "Найдено групп возможных дубликатов: {n}",
    "Categorization finished": "Распределение по категориям завершено",
    "Categories used: {c}, uncategorized: {u}": "Использовано категорий: {c}, без категории: {u}",
    "Analysis refreshed": "Анализ обновлён",
    "Rules and thresholds re-applied": "Правила и пороги применены заново",
    "Reading file": "Чтение файла",
    "Validating": "Проверка",
    "Applying approved changes": "Применение одобренных изменений",
    "Done": "Готово",
    "No vault loaded": "Хранилище не загружено",
    "Not analysed": "Не проанализировано",
    "Nothing to export": "Нечего экспортировать",
    "Import a Bitwarden JSON export first.": "Сначала импортируйте JSON-экспорт Bitwarden.",
    "Pending changes": "Ожидающие изменения",
    "Pending changes: {pending}. They will NOT be applied. Export with approved changes: {approved}?": (
        "Ожидающих изменений: {pending}. Они НЕ будут применены. Экспортировать с "
        "одобренными изменениями: {approved}?"
    ),
    "Export organized vault": "Экспорт упорядоченного хранилища",
    "Exporting…": "Экспорт…",
    "Exported to {name}": "Экспортировано в {name}",
    "Export completed": "Экспорт завершён",
    "Export failed": "Ошибка экспорта",
    "Items: {n}, changes applied: {a}": "Записей: {n}, применено изменений: {a}",
    "Summary report: {name}": "Отчёт: {name}",
    "Saved {name}\n\nRenamed: {renamed}\nMoved: {moved}\nCategorised: {categorized}\n"
    "Deleted: {deleted}\nMerged: {merged}\nFolders created: {folders}": (
        "Сохранено: {name}\n\nПереименовано: {renamed}\nПеремещено: {moved}\n"
        "Распределено по категориям: {categorized}\nУдалено: {deleted}\nОбъединено: {merged}\n"
        "Создано папок: {folders}"
    ),
    "The original file was not modified. Store the export securely and delete it after "
    "importing into Bitwarden.": (
        "Исходный файл не изменён. Храните экспорт в надёжном месте и удалите его после импорта в Bitwarden."
    ),
    # importer errors / warnings
    "File not found: {name}": "Файл не найден: {name}",
    "Not a file: {name}": "Это не файл: {name}",
    "The selected file is empty.": "Выбранный файл пуст.",
    "The file is too large ({size} MiB). Limit is {limit} MiB.": (
        "Файл слишком большой ({size} МиБ). Предел — {limit} МиБ."
    ),
    "The file is not valid UTF-8 text.": "Файл не является корректным текстом UTF-8.",
    "Invalid JSON (line {line}, column {col}).": "Некорректный JSON (строка {line}, столбец {col}).",
    "Not a Bitwarden export: top-level JSON must be an object.": (
        "Это не экспорт Bitwarden: верхний уровень JSON должен быть объектом."
    ),
    "This is an encrypted Bitwarden export. Please export your vault as unencrypted JSON "
    "(File > Export vault > .json) and keep the file in a safe location.": (
        "Это зашифрованный экспорт Bitwarden. Экспортируйте хранилище как незашифрованный "
        "JSON (Файл > Экспорт хранилища > .json) и храните файл в надёжном месте."
    ),
    "Not a Bitwarden export: the 'items' list is missing.": (
        "Это не экспорт Bitwarden: отсутствует список «items»."
    ),
    "Not a Bitwarden export: 'items' must be a list.": (
        "Это не экспорт Bitwarden: «items» должен быть списком."
    ),
    "Invalid export: '{key}' must be a list.": "Некорректный экспорт: «{key}» должен быть списком.",
    "Invalid export: item #{n} is not an object.": "Некорректный экспорт: запись №{n} не является объектом.",
    "Item #{n} has an unknown type ({t}); it will be preserved.": (
        "Запись №{n} имеет неизвестный тип ({t}); она будет сохранена без изменений."
    ),
    "Duplicate item id found at item #{n}.": "Повторяющийся id у записи №{n}.",
    "Item #{n} has a malformed 'login' section.": "У записи №{n} повреждён раздел «login».",
    # categorizer / duplicates reasons
    "Website matches {d}": "Сайт совпадает с {d}",
    "Name contains '{kw}'": "Название содержит «{kw}»",
    "Folder '{f}' suggests it": "Подсказано папкой «{f}»",
    "Username e-mail domain": "Домен почты пользователя",
    "Payment card item": "Платёжная карта",
    "Same item id": "Одинаковый id записи",
    "Same name, username and website": "Одинаковые название, пользователь и сайт",
    "Same username on {dom}": "Тот же пользователь на {dom}",
    "Similar item names": "Похожие названия записей",
    # exporter
    "item not found": "запись не найдена",
    "organization exports use collections, not folders": (
        "в экспортах организаций используются коллекции, а не папки"
    ),
    "category kept as app metadata (categories-as-folders off)": (
        "категория не записана (применение категорий как папок выключено)"
    ),
    "explicit folder move takes precedence over category": ("явное перемещение в папку важнее категории"),
    "Export validation failed: {e}": "Проверка экспорта не пройдена: {e}",
    "Export validation failed: item references a missing folder.": (
        "Проверка экспорта не пройдена: запись ссылается на несуществующую папку."
    ),
    "Refusing to overwrite the original vault file. Choose a new file name.": (
        "Перезапись исходного файла хранилища запрещена. Выберите другое имя файла."
    ),
    "Refusing to overwrite the original vault file.": "Перезапись исходного файла хранилища запрещена.",
    "Export verification failed: written file differs.": (
        "Проверка экспорта не пройдена: записанный файл отличается."
    ),
    "Export Summary": "Отчёт об экспорте",
    "Generated: {t}": "Создан: {t}",
    "Source file: {name}": "Исходный файл: {name}",
    "Output file: {name}": "Файл результата: {name}",
    "Metric": "Показатель",
    "Value": "Значение",
    "Items before": "Записей до",
    "Items after": "Записей после",
    "Renamed": "Переименовано",
    "Moved to folder": "Перемещено в папку",
    "Categorised (as folder)": "Распределено по категориям (как папки)",
    "Deleted": "Удалено",
    "Folders created": "Создано папок",
    "Pending (not applied)": "Ожидают (не применены)",
    "Rejected (not applied)": "Отклонены (не применены)",
    "Applied changes": "Применённые изменения",
    "No approved changes - the export is identical to the source data.": (
        "Нет одобренных изменений — экспорт совпадает с исходными данными."
    ),
    "Skipped": "Пропущено",
    "Passwords, TOTP secrets, notes, custom fields and passkeys were preserved unchanged and "
    "are not included in this report.": (
        "Пароли, секреты TOTP, заметки, дополнительные поля и ключи доступа сохранены без "
        "изменений и не включены в этот отчёт."
    ),
    # ------------------------------------------------------------ merge (v1.1)
    "Merge": "Объединение",
    "Merge…": "Объединить…",
    "Merge detector": "Поиск объединений",
    "Merge proposed": "Предложено объединение",
    "Merge proposals added: {n}": "Добавлено предложений объединения: {n}",
    "Merged (passkey moved)": "Объединено (ключ доступа перенесён)",
    "Cannot merge": "Объединение невозможно",
    "Passkeys to merge": "Можно объединить",
    "Passkey item": "Запись с ключом доступа",
    "Password item": "Запись с паролем",
    "Propose Merge for Checked": "Объединить отмеченные",
    "Finding passkeys to merge": "Поиск ключей для объединения",
    "Categorizing": "Распределение по категориям",
    "Scanning duplicates": "Поиск дубликатов",
    "Detecting passkeys": "Поиск ключей доступа",
    "Suggesting names": "Подбор названий",
    "A password and a passkey of the same account are stored as separate items. Merging moves "
    "the passkey unchanged into the password item; the empty passkey item is removed from the "
    "export. Applied only after approval.": (
        "Пароль и ключ доступа одного аккаунта хранятся отдельными записями. Объединение "
        "переносит ключ доступа без изменений в запись с паролем, а пустая запись с ключом "
        "исключается из экспорта. Применяется только после одобрения."
    ),
    "Select two items of one account: a password item and a passkey item": (
        "Выберите две записи одного аккаунта: с паролем и с ключом доступа"
    ),
    "Select exactly two items: the password item and the passkey item of one account.": (
        "Выберите ровно две записи: запись с паролем и запись с ключом доступа одного аккаунта."
    ),
    "The passkey from '{src}' will be moved unchanged into '{dst}', and '{src}' will be removed "
    "from the exported file. This happens only after you approve the proposal in Review "
    "Changes. Continue?": (
        "Ключ доступа из «{src}» будет без изменений перенесён в «{dst}», а «{src}» будет "
        "исключена из экспортируемого файла. Это произойдёт только после одобрения в "
        "«Проверке изменений». Продолжить?"
    ),
    "Same website {dom}, one username is empty": "Тот же сайт {dom}, у одной записи нет пользователя",
    "An item cannot be merged with itself.": "Запись нельзя объединить саму с собой.",
    "Only login items can be merged.": "Объединять можно только логины.",
    "The items belong to different owners (personal / organization).": (
        "Записи принадлежат разным владельцам (личное хранилище / организация)."
    ),
    "The item to merge has no passkey.": "В объединяемой записи нет ключа доступа.",
    "The passkey record is malformed.": "Запись ключа доступа повреждена.",
    "The item contains more than one passkey.": "Запись содержит больше одного ключа доступа.",
    "The target item already has a passkey (Bitwarden stores one per login).": (
        "В целевой записи уже есть ключ доступа (Bitwarden хранит один ключ на логин)."
    ),
    "The passkey item also contains {what}; merging would lose it.": (
        "Запись с ключом доступа содержит также: {what}; при объединении это потеряется."
    ),
    "password": "пароль",
    "notes": "заметки",
    "custom fields": "доп. поля",
    "attachments": "вложения",
    "Different usernames: these are different accounts.": (
        "Разные имена пользователей: это разные аккаунты."
    ),
    "The items have no website in common.": "У записей нет общего сайта.",
    "merge target not found": "запись для объединения не найдена",
    "the merge target is marked for deletion": "запись для объединения помечена к удалению",
    "the merge target already received a passkey": "запись для объединения уже получила ключ доступа",
    "Delete and merge proposals cannot be edited; reject or remove them instead.": (
        "Предложения удаления и объединения нельзя изменить; отклоните или уберите их."
    ),
    "'{action}' changes cannot be edited.": "Изменения типа «{action}» нельзя редактировать.",
    "A merge needs a different target item.": "Для объединения нужна другая запись.",
    "The proposed value is identical to the original value.": "Новое значение совпадает с исходным.",
    "Unknown change #{id}": "Неизвестное изменение №{id}",
    # ---- updates (1.2.0)
    "A new version {v} is available (you have {cur}).": "Доступна новая версия {v} (у вас {cur}).",
    (
        "Automatic installation works only for the Windows EXE. Download the new version from the "
        "releases page."
    ): (
        "Автоматическая установка работает только для Windows EXE. Скачайте новую версию со страницы релизов."
    ),
    "Bitwarden Organizer was updated to version {v}.": "Bitwarden Organizer обновлён до версии {v}.",
    "Check for Updates": "Проверить обновления",
    "Check for updates automatically when the program starts": (
        "Автоматически проверять обновления при запуске программы"
    ),
    "Checking for updates…": "Проверка обновлений…",
    "Could not check for updates: {e}": "Не удалось проверить обновления: {e}",
    "Current version: {v}": "Текущая версия: {v}",
    "Downloading update {v}…": "Загрузка обновления {v}…",
    "Items loaded: {n}": "Загружено записей: {n}",
    "Later": "Позже",
    "Local processing": "Локальная обработка",
    "Only a small update file is requested from GitHub. Vault data is never sent.": (
        "С GitHub запрашивается только небольшой файл обновления. Данные хранилища никогда не отправляются."
    ),
    "Open download page": "Открыть страницу загрузки",
    "Ready · vault data stays on this device": "Готово · данные хранилища остаются на этом устройстве",
    "Restart the program now?": "Перезапустить программу сейчас?",
    "The update could not be installed: {e}": "Не удалось установить обновление: {e}",
    "Update available": "Доступно обновление",
    "Update failed": "Ошибка обновления",
    "Update installed": "Обновление установлено",
    "Update now": "Обновить сейчас",
    "Update {v} installed ({kind}, {mb:.1f} MiB downloaded).": (
        "Обновление {v} установлено ({kind}, загружено {mb:.1f} МиБ)."
    ),
    "Updates": "Обновления",
    (
        "Updates are delta updates: only the changed part is downloaded. The result is verified with "
        "SHA-256 before it replaces the program."
    ): (
        "Обновления дельта-типа: загружается только изменённая часть. Перед заменой программы "
        "результат проверяется по SHA-256."
    ),
    (
        "Vault data never leaves this device: no telemetry or analytics. The only network request is "
        "the optional update check."
    ): (
        "Данные хранилища не покидают устройство: нет телеметрии и аналитики. Единственный сетевой "
        "запрос — необязательная проверка обновлений."
    ),
    "Vault data never leaves this device; no telemetry": (
        "Данные хранилища не покидают устройство; нет телеметрии"
    ),
    "Version {v}": "Версия {v}",
    "Version {v} is available.": "Доступна версия {v}.",
    "What's new": "Что нового",
    "You have the latest version ({v}).": "У вас последняя версия ({v}).",
    "delta update": "дельта-обновление",
    "full download": "полная загрузка",
}
