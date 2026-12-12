package app.bworganizer.core

/**
 * Russian strings used only by the Android app (the shared dictionary is generated
 * from the desktop app/i18n_ru.py). The completeness test in core/src/test checks that
 * every translated literal of the Android sources is translated.
 */
internal val RU_ANDROID: Map<String, String> = mapOf(
    "Open menu" to "Открыть меню",
    "Close" to "Закрыть",
    "Selected: {n}" to "Выбрано: {n}",
    "Clear selection" to "Снять выделение",
    "Save report" to "Сохранить отчёт",
    "Report saved" to "Отчёт сохранён",
    "Choose a new file name: the export must not replace the imported file." to
        "Выберите новое имя файла: экспорт не должен заменять импортированный файл.",
    "Block screenshots and screen recording" to "Запретить скриншоты и запись экрана",
    "Protects passwords from appearing in the app switcher and screenshots." to
        "Пароли не попадут в скриншоты и в список недавних приложений.",
    "Could not read the file." to "Не удалось прочитать файл.",
    "Could not write the file." to "Не удалось записать файл.",
    "Group #{id}" to "Группа №{id}",
    "No items" to "Нет записей",
    "Folder name" to "Имя папки",
    "Delete…" to "Удалить…",
    "Analysing…" to "Анализ…",
    "Processing" to "Обработка",
    "Propose deletion" to "Предложить удаление",
    "Propose merge" to "Предложить объединение",
    "No duplicates found." to "Дубликаты не найдены.",
    "Shown: {n}" to "Показано: {n}",
    "Exports are checked after writing and contain only approved changes." to
        "Экспорт проверяется после записи и содержит только одобренные изменения.",
    "Standardised names generated from brands and websites. Tap a suggestion to edit it. " +
        "Nothing is renamed without approval." to
        "Единообразные названия по брендам и сайтам. Нажмите на предложение, чтобы изменить его. " +
        "Без одобрения ничего не переименовывается.",
    "Update {v} downloaded ({kind}, {mb} MiB). Confirm the installation." to
        "Обновление {v} загружено ({kind}, {mb} МиБ). Подтвердите установку.",
    "Allow installing apps from this source, then check for updates again." to
        "Разрешите установку приложений из этого источника, затем снова проверьте обновления.",
)
