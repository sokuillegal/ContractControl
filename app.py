
from datetime import date, datetime, timedelta

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from database import (
    add_contract,
    add_counterparty,
    add_obligation,
    get_all_contracts,
    get_all_counterparties,
    get_all_obligations,
    get_connection,
    init_db,
    update_obligation_status,
)

app = Flask(__name__)
app.secret_key = "contract-control-local-secret-key"


@app.route("/")
def dashboard():
    init_db()

    today = date.today().isoformat()
    upcoming_date = (date.today() + timedelta(days=7)).isoformat()

    with get_connection() as connection:
        total_contracts = connection.execute(
            "SELECT COUNT(*) FROM contracts"
        ).fetchone()[0]

        active_contracts = connection.execute(
            "SELECT COUNT(*) FROM contracts WHERE status = 'Действует'"
        ).fetchone()[0]

        overdue_obligations = connection.execute(
            """
            SELECT COUNT(*)
            FROM obligations
            WHERE due_date < ? AND status != 'Выполнено'
            """,
            (today,),
        ).fetchone()[0]

        upcoming_obligations = connection.execute(
            """
            SELECT COUNT(*)
            FROM obligations
            WHERE due_date BETWEEN ? AND ?
              AND status != 'Выполнено'
            """,
            (today, upcoming_date),
        ).fetchone()[0]

        recent_contracts = connection.execute(
            """
            SELECT contracts.*, counterparties.name AS counterparty_name
            FROM contracts
            JOIN counterparties
                ON contracts.counterparty_id = counterparties.id
            ORDER BY contracts.created_at DESC
            LIMIT 5
            """
        ).fetchall()

    return render_template(
        "dashboard.html",
        total_contracts=total_contracts,
        active_contracts=active_contracts,
        overdue_obligations=overdue_obligations,
        upcoming_obligations=upcoming_obligations,
        recent_contracts=recent_contracts,
    )


@app.route("/counterparties", methods=["GET", "POST"])
def counterparties():
    if request.method == "POST":
        name = request.form.get("name", "").strip()

        if not name:
            flash("Укажите название контрагента.", "error")
            return redirect(url_for("counterparties"))

        add_counterparty(
            name=name,
            inn=request.form.get("inn", "").strip(),
            contact_person=request.form.get("contact_person", "").strip(),
            phone=request.form.get("phone", "").strip(),
            email=request.form.get("email", "").strip(),
            address=request.form.get("address", "").strip(),
        )

        flash("Контрагент успешно добавлен.", "success")
        return redirect(url_for("counterparties"))

    return render_template(
        "counterparties.html",
        counterparties=get_all_counterparties(),
    )


@app.route("/contracts", methods=["GET", "POST"])
def contracts():
    if request.method == "POST":
        contract_number = request.form.get("contract_number", "").strip()
        title = request.form.get("title", "").strip()
        counterparty_id = request.form.get("counterparty_id", "")
        start_date = request.form.get("start_date", "")
        end_date = request.form.get("end_date", "")
        amount_text = request.form.get("amount", "0").strip()
        status = request.form.get("status", "Действует")
        description = request.form.get("description", "").strip()

        if not all([
            contract_number,
            title,
            counterparty_id,
            start_date,
            end_date,
        ]):
            flash("Заполните все обязательные поля.", "error")
            return redirect(url_for("contracts"))

        try:
            counterparty_id = int(counterparty_id)
            amount = float(amount_text.replace(",", "."))
        except ValueError:
            flash("Проверьте контрагента и сумму договора.", "error")
            return redirect(url_for("contracts"))

        if amount < 0:
            flash("Сумма договора не может быть отрицательной.", "error")
            return redirect(url_for("contracts"))

        if end_date < start_date:
            flash("Дата окончания не может быть раньше даты начала.", "error")
            return redirect(url_for("contracts"))

        with get_connection() as connection:
            counterparty = connection.execute(
                "SELECT id FROM counterparties WHERE id = ?",
                (counterparty_id,),
            ).fetchone()

        if counterparty is None:
            flash("Выбранный контрагент не найден.", "error")
            return redirect(url_for("contracts"))

        add_contract(
            contract_number,
            title,
            counterparty_id,
            start_date,
            end_date,
            amount,
            status,
            description,
        )

        flash("Договор успешно зарегистрирован.", "success")
        return redirect(url_for("contracts"))

    return render_template(
        "contracts.html",
        contracts=get_all_contracts(),
        counterparties=get_all_counterparties(),
    )


@app.route("/obligations", methods=["GET", "POST"])
def obligations():
    if request.method == "POST":
        contract_id = request.form.get("contract_id", "")
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        due_date = request.form.get("due_date", "")

        if not all([contract_id, title, due_date]):
            flash("Заполните обязательные поля.", "error")
            return redirect(url_for("obligations"))

        try:
            contract_id = int(contract_id)
            datetime.strptime(due_date, "%Y-%m-%d")
        except ValueError:
            flash("Проверьте выбранный договор и дату.", "error")
            return redirect(url_for("obligations"))

        with get_connection() as connection:
            contract = connection.execute(
                "SELECT id FROM contracts WHERE id = ?",
                (contract_id,),
            ).fetchone()

        if contract is None:
            flash("Выбранный договор не найден.", "error")
            return redirect(url_for("obligations"))

        add_obligation(contract_id, title, description, due_date)

        flash("Обязательство успешно добавлено.", "success")
        return redirect(url_for("obligations"))

    return render_template(
        "obligations.html",
        obligations=get_all_obligations(),
        contracts=get_all_contracts(),
	today=date.today().isoformat(),
    )


@app.route("/obligations/<int:obligation_id>/status", methods=["POST"])
def change_obligation_status(obligation_id):
    status = request.form.get("status")

    allowed_statuses = ["Не выполнено", "Выполняется", "Выполнено"]

    if status not in allowed_statuses:
        flash("Недопустимый статус обязательства.", "error")
        return redirect(url_for("obligations"))

    update_obligation_status(obligation_id, status)
    flash("Статус обязательства обновлён.", "success")

    return redirect(url_for("obligations"))

@app.route("/reports")
def reports():
    init_db()

    today = date.today().isoformat()
    upcoming_date = (date.today() + timedelta(days=7)).isoformat()

    with get_connection() as connection:
        total_contracts = connection.execute(
            "SELECT COUNT(*) FROM contracts"
        ).fetchone()[0]

        active_contracts = connection.execute(
            "SELECT COUNT(*) FROM contracts WHERE status = 'Действует'"
        ).fetchone()[0]

        total_amount = connection.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM contracts"
        ).fetchone()[0]

        contract_statuses = connection.execute(
            """
            SELECT status, COUNT(*) AS count
            FROM contracts
            GROUP BY status
            ORDER BY status
            """
        ).fetchall()

        total_obligations = connection.execute(
            "SELECT COUNT(*) FROM obligations"
        ).fetchone()[0]

        completed_obligations = connection.execute(
            "SELECT COUNT(*) FROM obligations WHERE status = 'Выполнено'"
        ).fetchone()[0]

        overdue_obligations = connection.execute(
            """
            SELECT COUNT(*)
            FROM obligations
            WHERE due_date < ? AND status != 'Выполнено'
            """,
            (today,),
        ).fetchone()[0]

        upcoming_obligations = connection.execute(
            """
            SELECT COUNT(*)
            FROM obligations
            WHERE due_date BETWEEN ? AND ?
              AND status != 'Выполнено'
            """,
            (today, upcoming_date),
        ).fetchone()[0]

        obligation_statuses = connection.execute(
            """
            SELECT status, COUNT(*) AS count
            FROM obligations
            GROUP BY status
            ORDER BY status
            """
        ).fetchall()

        total_counterparties = connection.execute(
            "SELECT COUNT(*) FROM counterparties"
        ).fetchone()[0]

    return render_template(
        "reports.html",
        total_contracts=total_contracts,
        active_contracts=active_contracts,
        total_amount=total_amount,
        contract_statuses=contract_statuses,
        total_obligations=total_obligations,
        completed_obligations=completed_obligations,
        overdue_obligations=overdue_obligations,
        upcoming_obligations=upcoming_obligations,
        obligation_statuses=obligation_statuses,
        total_counterparties=total_counterparties,
    )

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
