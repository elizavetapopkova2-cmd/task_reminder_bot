from urllib.parse import unquote_plus

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.database import ACTIVE, DONE, Database
from app.keyboards import edit_task_fields, main_menu, stats_periods, tags_menu, task_actions
from app.states import AddComment, AddTask, EditTask
from app.utils import normalize_tags, parse_deadline


router = Router()


@router.message(Command("add"))
@router.message(F.text == "Добавить задачу")
async def add_task_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(AddTask.title)
    await message.answer("Введите название задачи.")


@router.message(Command("cancel"))
async def cancel_flow(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Текущий ввод отменен.", reply_markup=main_menu)


@router.message(AddTask.title)
async def add_task_title(message: Message, state: FSMContext, db: Database) -> None:
    if await _handle_navigation(message, state, db):
        return

    await state.update_data(title=message.text.strip())
    await state.set_state(AddTask.description)
    await message.answer("Введите описание задачи или отправьте '-' чтобы пропустить.")


@router.message(AddTask.description)
async def add_task_description(message: Message, state: FSMContext, db: Database) -> None:
    if await _handle_navigation(message, state, db):
        return

    description = message.text.strip()
    await state.update_data(description=None if description == "-" else description)
    await state.set_state(AddTask.deadline)
    await message.answer(
        "Введите срок и время напоминания в формате 20.06.2026 15:00.\n"
        "Если срок не нужен, отправьте '-'."
    )


@router.message(AddTask.deadline)
async def add_task_deadline(message: Message, state: FSMContext, db: Database) -> None:
    if await _handle_navigation(message, state, db):
        return

    try:
        deadline = parse_deadline(message.text)
    except ValueError:
        await message.answer("Не понял дату. Пример правильного формата: 20.06.2026 15:00")
        return

    await state.update_data(deadline_at=deadline)
    await state.set_state(AddTask.tags)
    await message.answer("Введите теги через запятую, например: учеба, диплом. Или отправьте '-'.")


@router.message(AddTask.tags)
async def add_task_tags(message: Message, state: FSMContext, db: Database) -> None:
    if await _handle_navigation(message, state, db):
        return

    user = message.from_user
    if not user:
        await message.answer("Не удалось определить пользователя.")
        return

    data = await state.get_data()
    tags = normalize_tags(message.text)
    task_id = db.add_task(
        user_id=user.id,
        title=data["title"],
        description=data.get("description"),
        deadline_at=data.get("deadline_at"),
        tags=tags,
    )
    await state.clear()
    await message.answer(f"Задача #{task_id} добавлена.", reply_markup=main_menu)


@router.message(Command("tasks"))
@router.message(F.text == "Активные задачи")
async def active_tasks(message: Message, db: Database, state: FSMContext | None = None) -> None:
    if state is not None:
        await state.clear()
    await send_task_list(message, db, ACTIVE, "Активные задачи")


@router.message(Command("completed"))
@router.message(F.text == "Выполненные")
async def completed_tasks(message: Message, db: Database, state: FSMContext | None = None) -> None:
    if state is not None:
        await state.clear()
    await send_task_list(message, db, DONE, "Выполненные задачи")


@router.message(Command("tags"))
@router.message(F.text == "По тегу")
async def choose_tag(message: Message, db: Database, state: FSMContext | None = None) -> None:
    if state is not None:
        await state.clear()

    if not message.from_user:
        return

    tags = db.list_tags(message.from_user.id)
    if not tags:
        await message.answer("Пока нет ни одного тега.")
        return

    await message.answer("Выберите тег:", reply_markup=tags_menu(tags))


@router.message(Command("stats"))
@router.message(F.text == "Статистика")
async def stats_menu(message: Message, state: FSMContext | None = None) -> None:
    if state is not None:
        await state.clear()
    await message.answer("Выберите период статистики.", reply_markup=stats_periods())


@router.callback_query(F.data.startswith("tag_filter:"))
async def tag_filter(callback: CallbackQuery, db: Database) -> None:
    tag = unquote_plus(callback.data.split(":", 1)[1])
    tasks = db.list_tasks_by_tag(callback.from_user.id, tag)
    if not tasks:
        await callback.message.answer(f"По тегу #{tag} задач не найдено.")
        await callback.answer()
        return

    await callback.message.answer(f"Задачи по тегу #{tag}")
    for task in tasks:
        await callback.message.answer(
            format_task(task, db.list_comments(task["id"], callback.from_user.id)),
            reply_markup=task_actions(task["id"]),
        )
    await callback.answer()


async def send_task_list(message: Message, db: Database, status: str, title: str) -> None:
    user = message.from_user
    if not user:
        return

    tasks = db.list_tasks(user.id, status=status)
    if not tasks:
        await message.answer("Список пуст.")
        return

    await message.answer(title)
    for task in tasks:
        await message.answer(
            format_task(task, db.list_comments(task["id"], user.id)),
            reply_markup=task_actions(task["id"]),
        )


@router.message(Command("done"))
async def done_command(message: Message, db: Database) -> None:
    task_id = _extract_task_id(message.text)
    if task_id is None or not message.from_user:
        await message.answer("Используйте формат: /done 3")
        return

    if db.complete_task(task_id, message.from_user.id):
        await message.answer(f"Задача #{task_id} отмечена как выполненная.")
    else:
        await message.answer("Задача не найдена или уже выполнена.")


@router.callback_query(F.data.startswith("task_done:"))
async def done_callback(callback: CallbackQuery, db: Database) -> None:
    task_id = int(callback.data.split(":", 1)[1])
    if db.complete_task(task_id, callback.from_user.id):
        await callback.message.answer(f"Задача #{task_id} выполнена.")
    else:
        await callback.message.answer("Задача не найдена или уже выполнена.")
    await callback.answer()


@router.callback_query(F.data.startswith("task_delete:"))
async def delete_callback(callback: CallbackQuery, db: Database) -> None:
    task_id = int(callback.data.split(":", 1)[1])
    if db.delete_task(task_id, callback.from_user.id):
        await callback.message.answer(f"Задача #{task_id} удалена.")
    else:
        await callback.message.answer("Задача не найдена.")
    await callback.answer()


@router.callback_query(F.data.startswith("task_edit:"))
async def edit_callback(callback: CallbackQuery, db: Database) -> None:
    task_id = int(callback.data.split(":", 1)[1])
    task = db.get_task(task_id, callback.from_user.id)
    if task is None:
        await callback.message.answer("Задача не найдена.")
        await callback.answer()
        return

    await callback.message.answer(
        f"Что изменить в задаче #{task_id}?",
        reply_markup=edit_task_fields(task_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("task_edit_field:"))
async def edit_field_callback(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    _, task_id, field = callback.data.split(":", 2)
    task_id_int = int(task_id)
    task = db.get_task(task_id_int, callback.from_user.id)
    if task is None:
        await callback.message.answer("Задача не найдена.")
        await callback.answer()
        return

    prompts = {
        "title": "Введите новое название задачи.",
        "description": "Введите новое описание или '-' чтобы очистить описание.",
        "deadline_at": "Введите новый срок в формате 20.06.2026 15:00 или '-' чтобы убрать срок.",
        "tags": "Введите новые теги через запятую или '-' чтобы убрать теги.",
    }
    await state.update_data(task_id=task_id_int, field=field)
    await state.set_state(EditTask.value)
    await callback.message.answer(prompts.get(field, "Введите новое значение."))
    await callback.answer()


@router.message(Command("comment"))
async def comment_command(message: Message, db: Database) -> None:
    if not message.from_user:
        return

    parts = message.text.split(maxsplit=2)
    if len(parts) < 3 or not parts[1].isdigit():
        await message.answer("Используйте формат: /comment 3 текст комментария")
        return

    task_id = int(parts[1])
    text = parts[2].strip()
    if db.add_comment(task_id, message.from_user.id, text):
        await message.answer(f"Комментарий добавлен к задаче #{task_id}.")
    else:
        await message.answer("Задача не найдена.")


@router.callback_query(F.data.startswith("task_comment:"))
async def comment_callback(callback: CallbackQuery, state: FSMContext) -> None:
    task_id = int(callback.data.split(":", 1)[1])
    await state.update_data(task_id=task_id)
    await state.set_state(AddComment.text)
    await callback.message.answer(f"Введите комментарий к задаче #{task_id}.")
    await callback.answer()


@router.message(AddComment.text)
async def save_comment(message: Message, state: FSMContext, db: Database) -> None:
    if await _handle_navigation(message, state, db):
        return

    if not message.from_user:
        return

    data = await state.get_data()
    task_id = int(data["task_id"])
    if db.add_comment(task_id, message.from_user.id, message.text.strip()):
        await message.answer("Комментарий добавлен.")
    else:
        await message.answer("Задача не найдена.")
    await state.clear()


@router.message(EditTask.value)
async def save_task_edit(message: Message, state: FSMContext, db: Database) -> None:
    if await _handle_navigation(message, state, db):
        return

    if not message.from_user:
        return

    data = await state.get_data()
    task_id = int(data["task_id"])
    field = data["field"]
    raw_value = (message.text or "").strip()

    if field == "title" and not raw_value:
        await message.answer("Название не может быть пустым. Введите новое название.")
        return

    if field == "deadline_at":
        try:
            value = parse_deadline(raw_value)
        except ValueError:
            await message.answer("Не понял дату. Пример правильного формата: 20.06.2026 15:00")
            return
    elif field in {"description", "tags"} and raw_value == "-":
        value = None
    else:
        value = raw_value

    if db.update_task_field(task_id, message.from_user.id, field, value):
        task = db.get_task(task_id, message.from_user.id)
        await message.answer("Задача обновлена.")
        if task is not None:
            await message.answer(
                format_task(task, db.list_comments(task_id, message.from_user.id)),
                reply_markup=task_actions(task_id),
            )
    else:
        await message.answer("Задача не найдена.")
    await state.clear()


def format_task(task, comments=None) -> str:
    lines = [
        f"#{task['id']} {task['title']}",
        f"Статус: {'выполнена' if task['status'] == DONE else 'активна'}",
    ]
    if task["description"]:
        lines.append(f"Описание: {task['description']}")
    if task["deadline_at"]:
        lines.append(f"Срок/напоминание: {task['deadline_at']}")
    if task["tags"]:
        lines.append(f"Теги: {task['tags']}")

    comments = comments or []
    if comments:
        lines.append("")
        lines.append("Комментарии:")
        for comment in comments[:3]:
            lines.append(f"- {comment['text']} ({comment['created_at']})")
    return "\n".join(lines)


def _extract_task_id(text: str | None) -> int | None:
    if not text:
        return None
    parts = text.split(maxsplit=1)
    if len(parts) != 2 or not parts[1].isdigit():
        return None
    return int(parts[1])


async def _handle_navigation(message: Message, state: FSMContext, db: Database) -> bool:
    text = (message.text or "").strip()

    if text == "Добавить задачу" or text == "/add":
        await state.clear()
        await state.set_state(AddTask.title)
        await message.answer("Введите название задачи.")
        return True

    if text == "Активные задачи" or text == "/tasks":
        await state.clear()
        await send_task_list(message, db, ACTIVE, "Активные задачи")
        return True

    if text == "Выполненные" or text == "/completed":
        await state.clear()
        await send_task_list(message, db, DONE, "Выполненные задачи")
        return True

    if text == "По тегу" or text == "/tags":
        await state.clear()
        if not message.from_user:
            return True
        tags = db.list_tags(message.from_user.id)
        if not tags:
            await message.answer("Пока нет ни одного тега.")
        else:
            await message.answer("Выберите тег:", reply_markup=tags_menu(tags))
        return True

    if text == "Статистика" or text == "/stats":
        await state.clear()
        await message.answer("Выберите период статистики.", reply_markup=stats_periods())
        return True

    if text == "/cancel":
        await state.clear()
        await message.answer("Текущий ввод отменен.", reply_markup=main_menu)
        return True

    return False
