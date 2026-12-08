import sqlite3

DATABASE = "cats.db"

#з'єднання з базою даних
def get_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection

#створює таблиці в базі даних, якщо вони ще не існують
def create_database():
    connection = get_connection()
    connection.execute("""
        CREATE TABLE IF NOT EXISTS saved_breeds (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            external_id TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            origin TEXT DEFAULT 'Невідомо',
            temperament TEXT DEFAULT '',
            description TEXT DEFAULT '',
            life_span TEXT DEFAULT '',
            weight TEXT DEFAULT '',
            image_url TEXT DEFAULT '',
            wikipedia_url TEXT DEFAULT '',
            rating REAL DEFAULT 0.0,
            note TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS search_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            query TEXT NOT NULL,
            searched_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    connection.commit()
    connection.close()

#отримує породу за її айді
def get_item_by_external_id(external_id):
    connection = get_connection()
    item = connection.execute(
        "SELECT * FROM saved_breeds WHERE external_id = ?",
        (external_id,)
    ).fetchone()
    connection.close()
    return item

#додає породу до бази даних, якщо вона ще не збережена
def add_item(
    external_id,
    name,
    origin="Невідомо",
    temperament="",
    description="",
    life_span="",
    weight="",
    image_url="",
    wikipedia_url="",
    rating=0.0,
    note=""
):
    connection = get_connection()
    try:
        cursor = connection.execute("""
            INSERT INTO saved_breeds (
                external_id, name, origin, temperament, description,
                life_span, weight, image_url, wikipedia_url, rating, note
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            external_id, name, origin, temperament, description,
            life_span, weight, image_url, wikipedia_url, rating, note
        ))
        connection.commit()
        return cursor.lastrowid
    except sqlite3.IntegrityError:
        return None
    finally:
        connection.close()

#отримує всі збережені породи з бази даних
def get_all_items():
    connection = get_connection()
    items = connection.execute(
        "SELECT * FROM saved_breeds ORDER BY id DESC"
    ).fetchall()
    connection.close()
    return items

#отримує породу за її айді
def get_item(item_id):
    connection = get_connection()
    item = connection.execute(
        "SELECT * FROM saved_breeds WHERE id = ?",
        (item_id,)
    ).fetchone()
    connection.close()
    return item

#функція для пошуку порід за запитом, походженням та сортуванням
def search_items(search_query="", origin="", sort_by="newest"):
    connection = get_connection()
    sql = "SELECT * FROM saved_breeds WHERE 1=1"
    params = []

    if search_query:
        sql += " AND (name LIKE ? OR origin LIKE ? OR temperament LIKE ?)"
        pattern = f"%{search_query}%"
        params.extend([pattern, pattern, pattern])

    if origin:
        sql += " AND origin = ?"
        params.append(origin)

    if sort_by == "rating":
        sql += " ORDER BY rating DESC, id DESC"
    elif sort_by == "name":
        sql += " ORDER BY name COLLATE NOCASE ASC"
    else:
        sql += " ORDER BY id DESC"

    items = connection.execute(sql, params).fetchall()
    connection.close()
    return items

#отримує список унікальних походжень порід з бази даних
def get_distinct_origins():
    connection = get_connection()
    rows = connection.execute("""
        SELECT DISTINCT origin FROM saved_breeds
        WHERE origin IS NOT NULL AND origin != ''
        ORDER BY origin ASC
    """).fetchall()
    connection.close()
    return [row["origin"] for row in rows]

#функція для оновлення рейтингу та нотатки породи за її айді
def update_item(item_id, rating, note):
    connection = get_connection()
    connection.execute(
        "UPDATE saved_breeds SET rating = ?, note = ? WHERE id = ?",
        (rating, note, item_id)
    )
    connection.commit()
    connection.close()

#функція для видалення породи з бази даних за її айді
def delete_item(item_id):
    connection = get_connection()
    connection.execute(
        "DELETE FROM saved_breeds WHERE id = ?",
        (item_id,)
    )
    connection.commit()
    connection.close()

#функція для додавання запиту до історії пошуку
def add_search_history(query):
    connection = get_connection()
    connection.execute(
        "INSERT INTO search_history (query) VALUES (?)",
        (query,)
    )
    connection.commit()
    connection.close()

#функція для отримання останніх 15 унікальних запитів з історії пошуку
def get_search_history():
    connection = get_connection()
    history = connection.execute("""
        SELECT query, MAX(searched_at) AS searched_at
        FROM search_history
        GROUP BY query
        ORDER BY MAX(id) DESC
        LIMIT 15
    """).fetchall()
    connection.close()
    return history