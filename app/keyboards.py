from urllib.parse import quote_plus

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup


main_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="Добавить задачу"), KeyboardButton(text="Активные задачи")],
        [KeyboardButton(text="Выполненные"), KeyboardButton(text="Статистика")],
        [KeyboardButton(text="По тегу")],
    ],
    resize_keyboard=True,
)


def task_actions(task_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Выполнено", callback_data=f"task_done:{task_id}"),
                InlineKeyboardButton(text="Комментарий", callback_data=f"task_comment:{task_id}"),
            ],
            [InlineKeyboardButton(text="Редактировать", callback_data=f"task_edit:{task_id}")],
            [InlineKeyboardButton(text="Удалить", callback_data=f"task_delete:{task_id}")],
        ]
    )


def edit_task_fields(task_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Название", callback_data=f"task_edit_field:{task_id}:title")],
            [InlineKeyboardButton(text="Описание", callback_data=f"task_edit_field:{task_id}:description")],
            [InlineKeyboardButton(text="Срок", callback_data=f"task_edit_field:{task_id}:deadline_at")],
            [InlineKeyboardButton(text="Теги", callback_data=f"task_edit_field:{task_id}:tags")],
        ]
    )


def stats_periods() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Неделя", callback_data="stats:week")],
            [InlineKeyboardButton(text="Месяц", callback_data="stats:month")],
            [InlineKeyboardButton(text="Год", callback_data="stats:year")],
        ]
    )


def tags_menu(tags: list[str]) -> InlineKeyboardMarkup:
    rows = []
    for tag in tags:
        rows.append([InlineKeyboardButton(text=f"#{tag}", callback_data=f"tag_filter:{quote_plus(tag)}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
