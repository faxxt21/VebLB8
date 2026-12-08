from flask import Flask, render_template, request, redirect, url_for, jsonify
import requests
import api_service
import database
app = Flask(__name__)
app.json.ensure_ascii = False
database.create_database()
NOTE_MAX_LENGTH = 300
NOTICES = {
    "saved": "Породу додано до збережених.",
    "duplicate": "Ця порода вже є у ваших збережених.",
    "deleted": "Запис видалено.",
}
#повертає значення з форми на оцінку 0-5
def parse_rating(value):
    rating = float(value)
    if rating != rating or rating < 0 or rating > 5:
        raise ValueError
    return rating
@app.route("/")
def home():
    recent_history = database.get_search_history()[:5]
    return render_template("index.html", recent_history=recent_history)
#повертає список пошукових запитів, які збережені у базі даних
@app.route("/search")
def search():
    try:
        query = api_service.validate_query(request.args.get("query", ""))
    except api_service.InvalidQueryError as err:
        return render_template(
            "index.html",
            error=str(err),
            query=request.args.get("query", "").strip(),
            recent_history=database.get_search_history()[:5]
        ), 400
    database.add_search_history(query)
    try:
        results = api_service.search_breeds(query)
    except api_service.ApiKeyError as err:
        return render_template(
            "index.html",
            error=str(err),
            query=query,
            recent_history=database.get_search_history()[:5]
        ), 503
    except requests.exceptions.Timeout:
        return render_template(
            "index.html",
            error="Перевищено час очікування відповіді від TheCatAPI. Спробуйте ще раз.",
            query=query,
            recent_history=database.get_search_history()[:5]
        ), 504
    except requests.exceptions.RequestException as err:
        app.logger.error("TheCatAPI error: %r", err)
        return render_template(
            "index.html",
            error="Зовнішній сервіс TheCatAPI недоступний. Спробуйте пізніше.",
            query=query,
            recent_history=database.get_search_history()[:5]
        ), 502
    except ValueError:
        return render_template(
            "index.html",
            error="Зовнішній сервіс повернув некоректну відповідь.",
            query=query,
            recent_history=database.get_search_history()[:5]
        ), 502
    saved_ids = {item["external_id"] for item in database.get_all_items()}
    return render_template(
        "results.html",
        results=results,
        query=query,
        saved_ids=saved_ids
    )
#деталі про породу за її айді
@app.route("/breed/<external_id>")
def breed_detail(external_id):
    try:
        breed = api_service.get_breed_by_id(external_id)
    except api_service.ApiKeyError as err:
        return render_template("breed_detail.html", error=str(err)), 503
    except requests.exceptions.RequestException:
        return render_template(
            "breed_detail.html",
            error="Сервіс TheCatAPI тимчасово недоступний."
        ), 502
    except ValueError:
        return render_template(
            "breed_detail.html",
            error="Помилка обробки відповіді зовнішнього сервісу."
        ), 502
    if breed is None:
        return render_template(
            "breed_detail.html",
            error="Породу не знайдено."
        ), 404
    is_saved = database.get_item_by_external_id(breed["external_id"]) is not None
    return render_template("breed_detail.html", breed=breed, is_saved=is_saved)
@app.route("/save", methods=["POST"])
def save_item():
    external_id = request.form.get("external_id", "").strip()
    name = request.form.get("name", "").strip()
    if not external_id or not name:
        return redirect(url_for("home"))
    if database.get_item_by_external_id(external_id) is not None:
        return redirect(url_for("saved", notice="duplicate"))
    try:
        rating = parse_rating(request.form.get("rating") or 0)
    except ValueError:
        rating = 0.0
    new_id = database.add_item(
        external_id=external_id,
        name=name,
        origin=request.form.get("origin", "").strip() or "Невідомо",
        temperament=request.form.get("temperament", "").strip(),
        description=request.form.get("description", "").strip(),
        life_span=request.form.get("life_span", "").strip(),
        weight=request.form.get("weight", "").strip(),
        image_url=request.form.get("image_url", "").strip(),
        wikipedia_url=request.form.get("wikipedia_url", "").strip(),
        rating=rating,
        note=request.form.get("note", "").strip()[:NOTE_MAX_LENGTH]
    )
    notice = "saved" if new_id is not None else "duplicate"
    return redirect(url_for("saved", notice=notice))
#повертає список збережених пород
@app.route("/saved")
def saved():
    q = request.args.get("q", "").strip()
    selected_origin = request.args.get("origin", "").strip()
    sort_by = request.args.get("sort", "newest").strip()
    items = database.search_items(
        search_query=q,
        origin=selected_origin,
        sort_by=sort_by
    )
    return render_template(
        "saved.html",
        items=items,
        origins=database.get_distinct_origins(),
        q=q,
        selected_origin=selected_origin,
        sort_by=sort_by,
        notice=NOTICES.get(request.args.get("notice", ""))
    )
#редагує збережену породу
@app.route("/edit/<int:item_id>", methods=["GET", "POST"])
def edit_item(item_id):
    item = database.get_item(item_id)
    if item is None:
        return "Запис не знайдено", 404
    if request.method == "POST":
        note = request.form.get("note", "").strip()
        try:
            rating = parse_rating(request.form.get("rating", ""))
        except ValueError:
            return render_template(
                "edit.html",
                item=item,
                error="Оцінка повинна бути числом від 0 до 5."
            ), 400
        if len(note) > NOTE_MAX_LENGTH:
            return render_template(
                "edit.html",
                item=item,
                error=f"Нотатка не може бути довшою за {NOTE_MAX_LENGTH} символів."
            ), 400
        database.update_item(item_id, rating, note)
        return redirect(url_for("saved"))
    return render_template("edit.html", item=item)
#видаляє породу за її айді
@app.route("/delete/<int:item_id>", methods=["POST"])
def delete_item(item_id):
    database.delete_item(item_id)
    return redirect(url_for("saved", notice="deleted"))
#повертає історію пошуку
@app.route("/history")
def history():
    return render_template("history.html", history=database.get_search_history())
TEXT_FIELDS = (
    "origin", "temperament", "description",
    "life_span", "weight", "image_url", "wikipedia_url"
)
def json_error(message, status):
    return jsonify({"error": message}), status
#перевіряє оцінку
def check_rating(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return "Поле rating повинно бути числом."
    if value != value or value < 0 or value > 5:
        return "Поле rating повинно бути в межах від 0 до 5."
    return None
#перевіряє нотатку
def check_note(value):
    if not isinstance(value, str):
        return "Поле note повинно бути рядком."
    if len(value.strip()) > NOTE_MAX_LENGTH:
        return f"Поле note не може бути довшим за {NOTE_MAX_LENGTH} символів."
    return None
#повертає список пород, які збережені у базі даних, з можливістю фільтрації та сортування
@app.route("/api/items", methods=["GET"])
def api_get_items():
    items = database.search_items(
        search_query=request.args.get("q", "").strip(),
        origin=request.args.get("origin", "").strip(),
        sort_by=request.args.get("sort", "newest").strip()
    )
    return jsonify([dict(item) for item in items]), 200
#повертає породу за її айді
@app.route("/api/items/<int:item_id>", methods=["GET"])
def api_get_item(item_id):
    item = database.get_item(item_id)
    if item is None:
        return json_error("Запис не знайдено", 404)
    return jsonify(dict(item)), 200
#додає породу до бази даних
@app.route("/api/items", methods=["POST"])
def api_create_item():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return json_error("Очікується JSON-об'єкт у тілі запиту", 400)
    external_id = data.get("external_id")
    name = data.get("name")
    if not isinstance(external_id, str) or not external_id.strip():
        return json_error("Поле external_id є обов'язковим рядком", 400)
    if not isinstance(name, str) or not name.strip():
        return json_error("Поле name є обов'язковим рядком", 400)
    texts = {}
    for field in TEXT_FIELDS:
        value = data.get(field, "")
        if not isinstance(value, str):
            return json_error(f"Поле {field} повинно бути рядком", 400)
        texts[field] = value.strip()
    texts["origin"] = texts["origin"] or "Невідомо"
    rating = data.get("rating", 0.0)
    error = check_rating(rating)
    if error:
        return json_error(error, 400)
    note = data.get("note", "")
    error = check_note(note)
    if error:
        return json_error(error, 400)
    if database.get_item_by_external_id(external_id.strip()) is not None:
        return json_error("Ця порода вже збережена", 409)
    new_id = database.add_item(
        external_id=external_id.strip(),
        name=name.strip(),
        rating=float(rating),
        note=note.strip(),
        **texts
    )
    if new_id is None:
        return json_error("Ця порода вже збережена", 409)
    return jsonify(dict(database.get_item(new_id))), 201
#оновлює оцінку та нотатку для збереженої породи
@app.route("/api/items/<int:item_id>", methods=["PATCH"])
def api_update_item(item_id):
    item = database.get_item(item_id)
    if item is None:
        return json_error("Запис не знайдено", 404)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return json_error("Очікується JSON-об'єкт у тілі запиту", 400)
    if "rating" not in data and "note" not in data:
        return json_error("Передайте хоча б одне поле для зміни: rating або note", 400)
    rating = data.get("rating", item["rating"])
    error = check_rating(rating)
    if error:
        return json_error(error, 400)
    note = data.get("note", item["note"])
    error = check_note(note)
    if error:
        return json_error(error, 400)
    database.update_item(item_id, float(rating), note.strip())
    return jsonify(dict(database.get_item(item_id))), 200
#видаляє породу за її айді
@app.route("/api/items/<int:item_id>", methods=["DELETE"])
def api_delete_item(item_id):
    if database.get_item(item_id) is None:
        return json_error("Запис не знайдено", 404)
    database.delete_item(item_id)
    return jsonify({"message": "Запис успішно видалено"}), 200
#обробка помилок
@app.errorhandler(404)
def not_found(error):
    if request.path.startswith("/api/"):
        return json_error("Ресурс не знайдено", 404)
    return "Сторінку не знайдено", 404
@app.errorhandler(405)
def method_not_allowed(error):
    if request.path.startswith("/api/"):
        return json_error("Метод не дозволений для цієї адреси", 405)
    return "Метод не дозволений", 405

if __name__ == "__main__":
    app.run(debug=True)