# -*- coding: utf-8 -*-
"""
Главный файл приложения системы приказов для школы «АСПЕКТ»
Подразделение «2-ая линия», Санкт-Петербург
"""

import os
import io
import re
from datetime import datetime, date
from flask import (Flask, render_template, request, redirect, url_for,
                   flash, send_file, jsonify)
from flask_sqlalchemy import SQLAlchemy

# --- Пути ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, 'instance')
os.makedirs(INSTANCE_DIR, exist_ok=True)

# --- Настройки Flask ---
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'aspect-school-secret-key-2026')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(INSTANCE_DIR, 'school.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

db = SQLAlchemy(app)

SCHOOL_NUMBER = 32
DIRECTOR_NAME = 'Пичугина К.К.'


# ============================================================
# ==================== МОДЕЛИ БАЗЫ ДАННЫХ ====================
# ============================================================

class School(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200))
    director = db.Column(db.String(200))
    school_number = db.Column(db.Integer, default=32)


class AcademicYear(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('school.id'))
    name = db.Column(db.String(50))
    enrollment_date = db.Column(db.Date)
    auto_create_until = db.Column(db.Date)


class Class(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('school.id'))
    name = db.Column(db.String(50))
    order_name = db.Column(db.String(100))
    contract_name = db.Column(db.String(100))


class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('school.id'))
    class_id = db.Column(db.Integer, db.ForeignKey('class.id'))
    full_name = db.Column(db.String(200))
    birth_date = db.Column(db.Date, nullable=True)
    parent_contacts = db.Column(db.String(200), nullable=True)

    class_obj = db.relationship('Class', backref='students')


class Contract(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'))
    class_id = db.Column(db.Integer, db.ForeignKey('class.id'))
    contract_number = db.Column(db.String(50))
    sign_date = db.Column(db.Date)
    status = db.Column(db.String(20), default='активный')

    student = db.relationship('Student', backref='contract', uselist=False)
    class_obj = db.relationship('Class')


class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('school.id'))
    academic_year_id = db.Column(db.Integer, db.ForeignKey('academic_year.id'))
    order_number = db.Column(db.String(50))
    order_date = db.Column(db.Date)
    student_ids = db.Column(db.Text)
    enrollment_date = db.Column(db.Date, nullable=True)

    academic_year = db.relationship('AcademicYear')


class ExpulsionOrder(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('school.id'))
    academic_year_id = db.Column(db.Integer, db.ForeignKey('academic_year.id'))
    order_number = db.Column(db.String(50))
    order_date = db.Column(db.Date)
    expulsion_date = db.Column(db.Date)
    is_mass = db.Column(db.Boolean, default=False)
    contract_id = db.Column(db.Integer, db.ForeignKey('contract.id'), nullable=True)
    class_id = db.Column(db.Integer, db.ForeignKey('class.id'), nullable=True)
    student_ids = db.Column(db.Text, nullable=True)

    contract = db.relationship('Contract')
    class_obj = db.relationship('Class')
    academic_year = db.relationship('AcademicYear')


class Teacher(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('school.id'))
    full_name = db.Column(db.String(200))


class Psychologist(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('school.id'))
    full_name = db.Column(db.String(200))


class Subgroup(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('school.id'))
    class_id = db.Column(db.Integer, db.ForeignKey('class.id'))
    academic_year_id = db.Column(db.Integer, db.ForeignKey('academic_year.id'))
    name = db.Column(db.String(100))
    teacher_id = db.Column(db.Integer, db.ForeignKey('teacher.id'), nullable=True)

    teacher = db.relationship('Teacher')


class StudentSubgroup(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'))
    subgroup_id = db.Column(db.Integer, db.ForeignKey('subgroup.id'))


class ClassPsychologist(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('school.id'))
    class_id = db.Column(db.Integer, db.ForeignKey('class.id'))
    academic_year_id = db.Column(db.Integer, db.ForeignKey('academic_year.id'))
    psychologist_id = db.Column(db.Integer, db.ForeignKey('psychologist.id'), nullable=True)

    psychologist = db.relationship('Psychologist')


class SubgroupOrder(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('school.id'))
    academic_year_id = db.Column(db.Integer, db.ForeignKey('academic_year.id'))
    class_id = db.Column(db.Integer, db.ForeignKey('class.id'))
    order_number = db.Column(db.String(50))
    order_date = db.Column(db.Date)


# ============================================================
# ============= МИГРАЦИИ И ИНИЦИАЛИЗАЦИЯ БД ==================
# ============================================================

def ensure_schema():
    with app.app_context():
        db.create_all()

        inspector = db.inspect(db.engine)

        def add_column_if_missing(table_name, column_name, column_type):
            if table_name not in inspector.get_table_names():
                return
            existing_columns = [c['name'] for c in inspector.get_columns(table_name)]
            if column_name not in existing_columns:
                db.session.execute(
                    db.text(f'ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type}')
                )
                print(f'  [+] Добавлена колонка {table_name}.{column_name}')

        add_column_if_missing('school', 'school_number', 'INTEGER DEFAULT 32')
        add_column_if_missing('academic_year', 'enrollment_date', 'DATE')
        add_column_if_missing('academic_year', 'auto_create_until', 'DATE')

        for year in AcademicYear.query.all():
            if year.enrollment_date is None:
                try:
                    start_year = int(year.name.split('-')[0])
                    year.enrollment_date = date(start_year, 9, 1)
                    year.auto_create_until = date(start_year, 8, 31)
                except (ValueError, IndexError):
                    year.enrollment_date = date(2026, 9, 1)
                    year.auto_create_until = date(2026, 8, 31)

        add_column_if_missing('class', 'order_name', 'VARCHAR(100)')
        add_column_if_missing('class', 'contract_name', 'VARCHAR(100)')

        if 'contract' in inspector.get_table_names():
            cols = [c['name'] for c in inspector.get_columns('contract')]
            if 'contract_number' not in cols and 'number' in cols:
                db.session.execute(db.text(
                    'ALTER TABLE contract RENAME COLUMN number TO contract_number'
                ))
            if 'sign_date' not in cols and 'date' in cols:
                db.session.execute(db.text(
                    'ALTER TABLE contract RENAME COLUMN date TO sign_date'
                ))
            if 'contract_number' not in cols and 'number' not in cols:
                db.session.execute(db.text(
                    'ALTER TABLE contract ADD COLUMN contract_number VARCHAR(50)'
                ))
            if 'sign_date' not in cols and 'date' not in cols:
                db.session.execute(db.text(
                    'ALTER TABLE contract ADD COLUMN sign_date DATE'
                ))
            if 'status' not in cols:
                db.session.execute(db.text(
                    "ALTER TABLE contract ADD COLUMN status VARCHAR(20) DEFAULT 'активный'"
                ))

        add_column_if_missing('expulsion_order', 'is_mass', 'BOOLEAN DEFAULT 0')
        add_column_if_missing('expulsion_order', 'contract_id', 'INTEGER')
        add_column_if_missing('expulsion_order', 'class_id', 'INTEGER')
        add_column_if_missing('expulsion_order', 'student_ids', 'TEXT')
        add_column_if_missing('order', 'enrollment_date', 'DATE')

        db.session.commit()

        for c in Class.query.filter((Class.order_name == None) | (Class.order_name == '')).all():
            c.order_name = c.name
            c.contract_name = c.name
        db.session.commit()


# ============================================================
# ============= ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ======================
# ============================================================

def generate_contract_number(full_name, class_name, school_number):
    """Генерирует номер договора: ААА/1Б/32"""
    words = full_name.strip().split()
    initials = ''.join([word[0].upper() for word in words if word])
    return f'{initials}/{class_name}/{school_number}'


def update_all_contract_numbers():
    """Автоматическое обновление номеров договоров"""
    school = School.query.first()
    if not school:
        return

    contracts = Contract.query.all()
    for contract in contracts:
        student = Student.query.get(contract.student_id)
        if student:
            class_name = ''
            cls = Class.query.get(contract.class_id)
            if cls:
                class_name = cls.name

            new_number = generate_contract_number(
                student.full_name,
                class_name,
                school.school_number or SCHOOL_NUMBER
            )

            if contract.contract_number != new_number:
                contract.contract_number = new_number

    db.session.commit()


def class_to_age_group(class_name):
    """1Б -> 1-я возрастная группа"""
    if not class_name:
        return 'возрастную группу'
    if 'возрастн' in class_name.lower():
        return class_name
    match = re.match(r'(\d+)', class_name)
    if match:
        num = match.group(1)
        return f'{num}-я возрастная группа'
    return class_name


def class_to_age_group_accusative(class_name):
    """1Б -> 1-ю возрастную группу"""
    if not class_name:
        return 'возрастную группу'
    if 'возрастн' in class_name.lower():
        return class_name
    match = re.match(r'(\d+)', class_name)
    if match:
        num = match.group(1)
        return f'{num}-ю возрастную группу'
    return class_name


def renumber_enrollment_orders(school_id, academic_year_id):
    """Перенумерация приказов о зачислении в хронологическом порядке"""
    academic_year = AcademicYear.query.get(academic_year_id)
    if not academic_year:
        return

    year_start = academic_year.name.split('-')[0] if academic_year.name else '2026'

    orders = Order.query.filter_by(
        school_id=school_id,
        academic_year_id=academic_year_id
    ).order_by(Order.order_date, Order.id).all()

    for idx, order in enumerate(orders, 1):
        order.order_number = f'{SCHOOL_NUMBER}-{idx}-{year_start}-З'

    db.session.commit()


def get_or_create_school(name, director):
    school = School.query.first()
    if not school:
        school = School(name=name, director=director, school_number=SCHOOL_NUMBER)
        db.session.add(school)
        db.session.commit()
    return school


def get_or_create_academic_year(school_id, year_name):
    year = AcademicYear.query.filter_by(school_id=school_id, name=year_name).first()
    if not year:
        try:
            start_year = int(year_name.split('-')[0])
        except (ValueError, IndexError):
            start_year = 2026
        year = AcademicYear(
            school_id=school_id,
            name=year_name,
            enrollment_date=date(start_year, 9, 1),
            auto_create_until=date(start_year, 8, 31)
        )
        db.session.add(year)
        db.session.commit()
    return year


def get_or_create_class(school_id, class_name):
    cls = Class.query.filter_by(school_id=school_id, name=class_name).first()
    if not cls:
        cls = Class(school_id=school_id, name=class_name,
                    order_name=class_name, contract_name=class_name)
        db.session.add(cls)
        db.session.commit()
    return cls


def format_date_ru(d):
    if not d:
        return ''
    if isinstance(d, str):
        try:
            d = datetime.strptime(d, '%Y-%m-%d').date()
        except ValueError:
            return d
    return d.strftime('%d.%m.%Y')


def parse_date(s):
    if not s:
        return None
    for fmt in ('%Y-%m-%d', '%d.%m.%Y'):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def get_default_academic_year():
    school = School.query.first()
    if not school:
        return None
    return get_or_create_academic_year(school.id, '2026-2027')


def get_next_expulsion_number(school_id, academic_year_id):
    last = ExpulsionOrder.query.filter_by(school_id=school_id, academic_year_id=academic_year_id) \
        .order_by(ExpulsionOrder.id.desc()).first()
    if last:
        try:
            parts = last.order_number.split('-')
            n = int(parts[1]) + 1
        except (ValueError, IndexError):
            n = 1
    else:
        n = 1
    year = AcademicYear.query.get(academic_year_id)
    year_start = year.name.split('-')[0] if year else '2026'
    return f'{SCHOOL_NUMBER}-{n}-{year_start}-О'


def academic_year_name(year_id):
    year = AcademicYear.query.get(year_id)
    return year.name if year else '2026-2027'


# ============================================================
# ============= КОНТЕКСТНЫЙ ПРОЦЕССОР ========================
# ============================================================

@app.context_processor
def inject_school():
    school = School.query.first()
    academic_years = AcademicYear.query.order_by(AcademicYear.name.desc()).all() if school else []
    return dict(
        school=school,
        current_year=datetime.now().year,
        academic_years=academic_years,
        format_date_ru=format_date_ru,
        class_to_age_group=class_to_age_group,
        class_to_age_group_accusative=class_to_age_group_accusative,
        generate_contract_number=generate_contract_number
    )


# ============================================================
# ============= ГЛАВНАЯ И НАСТРОЙКА ШКОЛЫ ===================
# ============================================================

@app.route('/')
def index():
    school = School.query.first()
    if not school:
        return redirect(url_for('setup'))

    academic_year = get_default_academic_year()

    students_count = Student.query.filter_by(school_id=school.id).count()

    expelled_count = db.session.query(Contract).join(Student).filter(
        Student.school_id == school.id,
        Contract.status == 'отчислен'
    ).count()

    active_count = db.session.query(Contract).join(Student).filter(
        Student.school_id == school.id,
        Contract.status == 'активный'
    ).count()

    new_students_count = 0
    if academic_year:
        orders_in_year = Order.query.filter_by(
            school_id=school.id,
            academic_year_id=academic_year.id
        ).all()
        new_student_ids = set()
        for order in orders_in_year:
            if order.student_ids:
                for sid in order.student_ids.split(','):
                    if sid.strip():
                        new_student_ids.add(int(sid.strip()))
        new_students_count = len(new_student_ids)

    orders_count = Order.query.count()
    expulsion_count = ExpulsionOrder.query.count()

    return render_template('index.html',
                           students_count=students_count,
                           active_count=active_count,
                           expelled_count=expelled_count,
                           new_students_count=new_students_count,
                           orders_count=orders_count,
                           expulsion_count=expulsion_count,
                           academic_year=academic_year)


@app.route('/setup', methods=['GET', 'POST'])
def setup():
    school = School.query.first()
    if school and request.method == 'GET':
        return redirect(url_for('index'))

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        director = request.form.get('director', '').strip()
        school_number = request.form.get('school_number', '').strip()

        if not name or not director:
            flash('Заполните все обязательные поля', 'error')
            return redirect(url_for('setup'))

        try:
            school_number_int = int(school_number) if school_number else SCHOOL_NUMBER
        except ValueError:
            school_number_int = SCHOOL_NUMBER

        if school:
            school.name = name
            school.director = director
            school.school_number = school_number_int
        else:
            school = School(name=name, director=director, school_number=school_number_int)
            db.session.add(school)
        db.session.commit()

        get_or_create_academic_year(school.id, '2026-2027')

        flash('Школа успешно настроена!', 'success')
        return redirect(url_for('index'))

    return render_template('setup.html')


# ============================================================
# ============= УПРАВЛЕНИЕ УЧЕНИКАМИ =========================
# ============================================================

@app.route('/students')
def students():
    school = School.query.first()
    if not school:
        return redirect(url_for('setup'))

    class_id = request.args.get('class_id', type=int)
    search = request.args.get('search', '').strip()

    classes = Class.query.filter_by(school_id=school.id).order_by(Class.name).all()

    query = db.session.query(Student, Class, Contract).outerjoin(
        Class, Student.class_id == Class.id
    ).outerjoin(
        Contract, Student.id == Contract.student_id
    ).filter(Student.school_id == school.id)

    if class_id:
        query = query.filter(Student.class_id == class_id)

    if search:
        words = search.split()
        for word in words:
            pattern = f'%{word}%'
            query = query.filter(
                db.or_(
                    Student.full_name.ilike(pattern),
                    Class.name.ilike(pattern)
                )
            )

    query = query.order_by(Class.name, Student.full_name)

    results = query.all()

    students_data = []
    for student, cls, contract in results:
        students_data.append({
            'student': student,
            'class_obj': cls,
            'contract_status': contract.status if contract else None
        })

    return render_template('students.html',
                           students_data=students_data,
                           classes=classes,
                           current_class_id=class_id,
                           search=search)


@app.route('/students/<int:student_id>')
def student_view(student_id):
    school = School.query.first()
    if not school:
        return redirect(url_for('setup'))

    student = Student.query.get_or_404(student_id)
    contract = Contract.query.filter_by(student_id=student.id).first()

    enrollment_orders = []
    all_orders = Order.query.filter_by(school_id=school.id).order_by(Order.order_date).all()
    for order in all_orders:
        if order.student_ids:
            ids = [int(x.strip()) for x in order.student_ids.split(',') if x.strip()]
            if student.id in ids:
                enrollment_orders.append(order)

    expulsion_orders = []
    all_expulsion = ExpulsionOrder.query.filter_by(school_id=school.id).order_by(ExpulsionOrder.order_date).all()
    for order in all_expulsion:
        if not order.is_mass and order.contract_id and contract and order.contract_id == contract.id:
            expulsion_orders.append(order)
            continue
        if order.is_mass and order.student_ids:
            ids = [int(x.strip()) for x in order.student_ids.split(',') if x.strip()]
            if student.id in ids:
                expulsion_orders.append(order)

    # Все приказы для добавления ученика
    all_enrollment_orders = Order.query.filter_by(school_id=school.id).order_by(Order.order_date.desc()).all()

    return render_template('student_view.html',
                           student=student,
                           contract=contract,
                           enrollment_orders=enrollment_orders,
                           expulsion_orders=expulsion_orders,
                           all_enrollment_orders=all_enrollment_orders)


@app.route('/students/<int:student_id>/edit', methods=['GET', 'POST'])
def student_edit(student_id):
    """Редактирование данных ученика"""
    school = School.query.first()
    if not school:
        return redirect(url_for('setup'))

    student = Student.query.get_or_404(student_id)
    classes = Class.query.filter_by(school_id=school.id).order_by(Class.name).all()

    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        class_name = request.form.get('class_name', '').strip()
        birth_date_str = request.form.get('birth_date', '').strip()
        parent_contacts = request.form.get('parent_contacts', '').strip()

        if not full_name or not class_name:
            flash('Укажите ФИО и класс', 'error')
            return redirect(url_for('student_edit', student_id=student.id))

        # Получаем или создаём класс
        cls = get_or_create_class(school.id, class_name)
        birth_date = parse_date(birth_date_str)

        # Проверяем, изменился ли класс
        class_changed = student.class_id != cls.id

        student.full_name = full_name
        student.class_id = cls.id
        student.birth_date = birth_date
        student.parent_contacts = parent_contacts or None

        # Если класс изменился - обновляем класс в договоре
        if class_changed:
            contract = Contract.query.filter_by(student_id=student.id).first()
            if contract:
                contract.class_id = cls.id

        db.session.commit()

        # Обновляем номера договоров
        update_all_contract_numbers()

        flash(f'Данные ученика {full_name} обновлены', 'success')
        return redirect(url_for('student_view', student_id=student.id))

    return render_template('student_edit.html',
                           student=student,
                           classes=classes)


@app.route('/students/<int:student_id>/delete', methods=['POST'])
def student_delete(student_id):
    """Удаление одного ученика"""
    school = School.query.first()
    if not school:
        return redirect(url_for('setup'))

    student = Student.query.get_or_404(student_id)
    student_name = student.full_name

    # Проверяем, есть ли ученик в приказах
    in_orders = False
    all_orders = Order.query.filter_by(school_id=school.id).all()
    for order in all_orders:
        if order.student_ids:
            ids = [int(x.strip()) for x in order.student_ids.split(',') if x.strip()]
            if student.id in ids:
                in_orders = True
                break

    if in_orders:
        flash(f'Нельзя удалить ученика {student_name}: он уже зачислен через приказы. Сначала удалите соответствующие приказы.', 'error')
        return redirect(url_for('student_view', student_id=student.id))

    # Удаляем связанные записи
    Contract.query.filter_by(student_id=student.id).delete()
    StudentSubgroup.query.filter_by(student_id=student.id).delete()
    db.session.delete(student)
    db.session.commit()

    flash(f'Ученик {student_name} удалён', 'success')
    return redirect(url_for('students'))


# ============================================================
# ============= УПРАВЛЕНИЕ ПРИКАЗАМИ ИЗ КАРТОЧКИ УЧЕНИКА ====
# ============================================================

@app.route('/students/<int:student_id>/add-to-order', methods=['POST'])
def student_add_to_order(student_id):
    """Добавить ученика в существующий приказ о зачислении"""
    school = School.query.first()
    if not school:
        return redirect(url_for('setup'))

    student = Student.query.get_or_404(student_id)
    order_id = request.form.get('order_id', type=int)

    if not order_id:
        flash('Выберите приказ', 'error')
        return redirect(url_for('student_view', student_id=student.id))

    order = Order.query.get(order_id)
    if not order:
        flash('Приказ не найден', 'error')
        return redirect(url_for('student_view', student_id=student.id))

    # Проверяем, есть ли уже ученик в приказе
    current_ids = [int(x.strip()) for x in order.student_ids.split(',') if x.strip()] if order.student_ids else []
    if student.id in current_ids:
        flash('Ученик уже есть в этом приказе', 'error')
        return redirect(url_for('student_view', student_id=student.id))

    # Добавляем ученика
    current_ids.append(student.id)
    order.student_ids = ','.join(str(x) for x in current_ids)

    # Создаём договор, если нет
    contract = Contract.query.filter_by(student_id=student.id).first()
    if not contract:
        contract_number = generate_contract_number(
            student.full_name,
            student.class_obj.name if student.class_obj else '',
            school.school_number or SCHOOL_NUMBER
        )
        contract = Contract(
            student_id=student.id,
            class_id=student.class_id,
            contract_number=contract_number,
            sign_date=order.order_date,
            status='активный'
        )
        db.session.add(contract)

    db.session.commit()

    # Перенумерация
    renumber_enrollment_orders(school.id, order.academic_year_id)

    flash(f'Ученик {student.full_name} добавлен в приказ {order.order_number}', 'success')
    return redirect(url_for('student_view', student_id=student.id))


@app.route('/students/<int:student_id>/remove-from-order/<int:order_id>', methods=['POST'])
def student_remove_from_order(student_id, order_id):
    """Удалить ученика из приказа о зачислении"""
    school = School.query.first()
    if not school:
        return redirect(url_for('setup'))

    student = Student.query.get_or_404(student_id)
    order = Order.query.get_or_404(order_id)

    # Удаляем ученика из списка
    current_ids = [int(x.strip()) for x in order.student_ids.split(',') if x.strip()] if order.student_ids else []
    if student.id in current_ids:
        current_ids.remove(student.id)

    if not current_ids:
        # Если приказ стал пустым - удаляем его
        db.session.delete(order)
        flash(f'Приказ {order.order_number} удалён (стал пустым)', 'success')
    else:
        order.student_ids = ','.join(str(x) for x in current_ids)
        flash(f'Ученик {student.full_name} удалён из приказа {order.order_number}', 'success')

    db.session.commit()

    # Перенумерация
    if order.academic_year_id:
        renumber_enrollment_orders(school.id, order.academic_year_id)

    return redirect(url_for('student_view', student_id=student.id))


@app.route('/students/<int:student_id>/create-order', methods=['POST'])
def student_create_order(student_id):
    """Создать новый приказ о зачислении для одного ученика"""
    school = School.query.first()
    if not school:
        return redirect(url_for('setup'))

    student = Student.query.get_or_404(student_id)

    order_date_str = request.form.get('order_date', '').strip()
    enrollment_date_str = request.form.get('enrollment_date', '').strip()
    academic_year_id = request.form.get('academic_year_id', type=int)

    if not order_date_str or not enrollment_date_str:
        flash('Укажите даты', 'error')
        return redirect(url_for('student_view', student_id=student.id))

    order_date = parse_date(order_date_str)
    enrollment_date = parse_date(enrollment_date_str)

    if not order_date or not enrollment_date:
        flash('Неверный формат даты', 'error')
        return redirect(url_for('student_view', student_id=student.id))

    if not academic_year_id:
        academic_year = get_default_academic_year()
        academic_year_id = academic_year.id if academic_year else None

    # Создаём приказ
    order = Order(
        school_id=school.id,
        academic_year_id=academic_year_id,
        order_number='',
        order_date=order_date,
        student_ids=str(student.id),
        enrollment_date=enrollment_date
    )
    db.session.add(order)

    # Создаём договор, если нет
    contract = Contract.query.filter_by(student_id=student.id).first()
    if not contract:
        contract_number = generate_contract_number(
            student.full_name,
            student.class_obj.name if student.class_obj else '',
            school.school_number or SCHOOL_NUMBER
        )
        contract = Contract(
            student_id=student.id,
            class_id=student.class_id,
            contract_number=contract_number,
            sign_date=order_date,
            status='активный'
        )
        db.session.add(contract)

    db.session.commit()

    # Перенумерация
    if academic_year_id:
        renumber_enrollment_orders(school.id, academic_year_id)

    # Получаем номер приказа
    new_order = Order.query.filter_by(
        school_id=school.id,
        academic_year_id=academic_year_id,
        order_date=order_date,
        student_ids=str(student.id)
    ).first()

    if new_order:
        flash(f'Приказ {new_order.order_number} создан', 'success')
    else:
        flash('Приказ создан', 'success')

    return redirect(url_for('student_view', student_id=student.id))


@app.route('/students/add', methods=['POST'])
def students_add():
    school = School.query.first()
    if not school:
        return redirect(url_for('setup'))

    full_name = request.form.get('full_name', '').strip()
    class_name = request.form.get('class_name', '').strip()
    birth_date_str = request.form.get('birth_date', '').strip()
    parent_contacts = request.form.get('parent_contacts', '').strip()

    if not full_name or not class_name:
        flash('Укажите ФИО и класс', 'error')
        return redirect(url_for('students'))

    cls = get_or_create_class(school.id, class_name)
    birth_date = parse_date(birth_date_str)

    student = Student(
        school_id=school.id,
        class_id=cls.id,
        full_name=full_name,
        birth_date=birth_date,
        parent_contacts=parent_contacts or None
    )
    db.session.add(student)
    db.session.commit()

    flash(f'Ученик {full_name} добавлен в класс {class_name}', 'success')
    return redirect(url_for('students'))


@app.route('/students/delete', methods=['POST'])
def students_delete():
    ids = request.form.getlist('student_ids')
    if not ids:
        flash('Не выбраны ученики для удаления', 'error')
        return redirect(url_for('students'))

    school = School.query.first()
    if not school:
        return redirect(url_for('setup'))

    deleted_count = 0
    skipped_names = []

    for sid in ids:
        student = Student.query.get(int(sid))
        if not student:
            continue

        in_orders = False
        all_orders = Order.query.filter_by(school_id=school.id).all()
        for order in all_orders:
            if order.student_ids:
                order_ids = [int(x.strip()) for x in order.student_ids.split(',') if x.strip()]
                if student.id in order_ids:
                    in_orders = True
                    break

        if in_orders:
            skipped_names.append(student.full_name)
            continue

        Contract.query.filter_by(student_id=student.id).delete()
        StudentSubgroup.query.filter_by(student_id=student.id).delete()
        db.session.delete(student)
        deleted_count += 1

    db.session.commit()

    if deleted_count > 0:
        flash(f'Удалено учеников: {deleted_count}', 'success')
    if skipped_names:
        flash(f'Не удалены (есть в приказах): {", ".join(skipped_names)}', 'error')

    return redirect(url_for('students'))


# ============================================================
# ============= ИМПОРТ УЧЕНИКОВ ИЗ EXCEL =====================
# ============================================================

@app.route('/students/import', methods=['GET', 'POST'])
def students_import():
    school = School.query.first()
    if not school:
        return redirect(url_for('setup'))

    if request.method == 'POST':
        file = request.files.get('file')
        if not file or not file.filename.endswith(('.xlsx', '.xls')):
            flash('Загрузите файл Excel (.xlsx)', 'error')
            return redirect(url_for('students_import'))

        try:
            import openpyxl
            wb = openpyxl.load_workbook(file, read_only=True)
            ws = wb.active

            count = 0
            for idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True)):
                if not row or not row[0]:
                    continue

                full_name = str(row[0]).strip()
                class_name = str(row[1]).strip() if row[1] else None
                birth_date = None

                if row[2]:
                    if hasattr(row[2], 'date'):
                        birth_date = row[2].date()
                    else:
                        birth_date = parse_date(str(row[2]).strip())

                if not full_name or not class_name:
                    continue

                cls = get_or_create_class(school.id, class_name)
                student = Student(
                    school_id=school.id,
                    class_id=cls.id,
                    full_name=full_name,
                    birth_date=birth_date
                )
                db.session.add(student)
                count += 1

            db.session.commit()
            flash(f'Импортировано учеников: {count}', 'success')
            return redirect(url_for('students'))

        except Exception as e:
            flash(f'Ошибка при импорте: {str(e)}', 'error')
            return redirect(url_for('students_import'))

    return render_template('students_import.html')


# ============================================================
# ============= ПРИКАЗЫ О ЗАЧИСЛЕНИИ (З) =====================
# ============================================================

@app.route('/orders', methods=['GET', 'POST'])
def orders():
    school = School.query.first()
    if not school:
        return redirect(url_for('setup'))

    update_all_contract_numbers()

    academic_year_id = request.args.get('year_id', type=int)
    search = request.args.get('search', '').strip()

    if not academic_year_id:
        academic_year = get_default_academic_year()
        academic_year_id = academic_year.id if academic_year else None
    else:
        academic_year = AcademicYear.query.get(academic_year_id)

    if request.method == 'POST':
        action = request.form.get('action', 'create')

        if action == 'delete':
            order_ids = request.form.getlist('order_ids')
            if not order_ids:
                flash('Не выбраны приказы для удаления', 'error')
                return redirect(url_for('orders', year_id=academic_year_id))

            count = 0
            for oid in order_ids:
                order = Order.query.get(int(oid))
                if order:
                    db.session.delete(order)
                    count += 1
            db.session.commit()

            if academic_year_id:
                renumber_enrollment_orders(school.id, academic_year_id)

            flash(f'Удалено приказов: {count}', 'success')
            return redirect(url_for('orders', year_id=academic_year_id, search=search))

        student_ids = request.form.getlist('student_ids')
        enrollment_date_str = request.form.get('enrollment_date', '').strip()
        order_date_str = request.form.get('order_date', '').strip()
        selected_year_id = request.form.get('academic_year_id', type=int)

        if not student_ids:
            flash('Выберите хотя бы одного ученика', 'error')
            return redirect(url_for('orders'))

        selected_year = AcademicYear.query.get(selected_year_id) if selected_year_id else academic_year

        enrollment_date = parse_date(enrollment_date_str)
        if not enrollment_date:
            if selected_year and selected_year.enrollment_date:
                enrollment_date = selected_year.enrollment_date
            else:
                flash('Укажите дату зачисления', 'error')
                return redirect(url_for('orders'))

        order_date = parse_date(order_date_str)
        if not order_date:
            order_date = date.today()

        order = Order(
            school_id=school.id,
            academic_year_id=selected_year.id,
            order_number='',
            order_date=order_date,
            student_ids=','.join(student_ids),
            enrollment_date=enrollment_date
        )
        db.session.add(order)

        for sid in student_ids:
            student = Student.query.get(int(sid))
            if student:
                existing = Contract.query.filter_by(student_id=student.id).first()
                if not existing:
                    contract_number = generate_contract_number(
                        student.full_name,
                        student.class_obj.name if student.class_obj else '',
                        school.school_number or SCHOOL_NUMBER
                    )
                    contract = Contract(
                        student_id=student.id,
                        class_id=student.class_id,
                        contract_number=contract_number,
                        sign_date=date.today(),
                        status='активный'
                    )
                    db.session.add(contract)

        db.session.commit()
        renumber_enrollment_orders(school.id, selected_year.id)

        new_order = Order.query.filter_by(
            school_id=school.id,
            academic_year_id=selected_year.id,
            order_date=order_date,
            student_ids=','.join(student_ids)
        ).first()

        if new_order:
            flash(f'Приказ {new_order.order_number} создан', 'success')
        else:
            flash('Приказ создан', 'success')

        return redirect(url_for('orders', year_id=selected_year.id))

    all_orders_list = Order.query.filter_by(school_id=school.id, academic_year_id=academic_year_id) \
        .order_by(Order.order_date, Order.id).all() if academic_year_id else []

    orders_list = all_orders_list
    matched_student_names = {}

    if search:
        search_words = search.strip().split()
        filtered_orders = []

        for order in all_orders_list:
            if not order.student_ids:
                continue

            order_student_ids = [int(x.strip()) for x in order.student_ids.split(',') if x.strip()]
            matched_names = []

            for sid in order_student_ids:
                student = Student.query.get(sid)
                if student:
                    full_name_lower = student.full_name.lower()
                    if all(word.lower() in full_name_lower for word in search_words):
                        matched_names.append(student.full_name)

            if matched_names:
                filtered_orders.append(order)
                matched_student_names[order.id] = matched_names

        orders_list = filtered_orders

    enrolled_student_ids = set()
    all_orders_for_check = Order.query.filter_by(school_id=school.id).all()
    for order in all_orders_for_check:
        if order.student_ids:
            for sid in order.student_ids.split(','):
                if sid.strip():
                    enrolled_student_ids.add(int(sid.strip()))

    available_query = db.session.query(Student, Class).outerjoin(
        Class, Student.class_id == Class.id
    ).filter(
        Student.school_id == school.id
    )

    if enrolled_student_ids:
        available_query = available_query.filter(~Student.id.in_(enrolled_student_ids))

    available_query = available_query.order_by(Class.name, Student.full_name)
    available_results = available_query.all()

    available_students = []
    for student, cls in available_results:
        contract = Contract.query.filter_by(student_id=student.id).first()
        available_students.append({
            'student': student,
            'class_obj': cls,
            'contract': contract,
            'has_contract': contract is not None,
            'contract_status': contract.status if contract else None
        })

    classes = Class.query.filter_by(school_id=school.id).order_by(Class.name).all()
    academic_years = AcademicYear.query.order_by(AcademicYear.name.desc()).all()

    return render_template('orders.html',
                           orders=orders_list,
                           matched_student_names=matched_student_names,
                           classes=classes,
                           available_students=available_students,
                           academic_year=academic_year,
                           academic_years=academic_years,
                           current_year_id=academic_year_id,
                           today=date.today().strftime('%Y-%m-%d'),
                           search=search,
                           enrolled_count=len(enrolled_student_ids),
                           total_students=Student.query.filter_by(school_id=school.id).count())


@app.route('/orders/<int:order_id>/view')
def order_view(order_id):
    order = Order.query.get_or_404(order_id)
    school = School.query.first()

    update_all_contract_numbers()

    student_ids = [int(x) for x in order.student_ids.split(',') if x.strip()]
    students_list = [Student.query.get(sid) for sid in student_ids if Student.query.get(sid)]

    students_data = []
    for student in students_list:
        if not student:
            continue
        contract = Contract.query.filter_by(student_id=student.id).first()
        students_data.append({
            'student': student,
            'contract': contract
        })

    return render_template('order_view.html',
                           order=order,
                           students_data=students_data,
                           director=DIRECTOR_NAME,
                           school=school)


@app.route('/orders/<int:order_id>/delete', methods=['POST'])
def order_delete(order_id):
    school = School.query.first()
    if not school:
        return redirect(url_for('setup'))

    order = Order.query.get_or_404(order_id)
    academic_year_id = order.academic_year_id

    db.session.delete(order)
    db.session.commit()

    if academic_year_id:
        renumber_enrollment_orders(school.id, academic_year_id)

    flash(f'Приказ удалён', 'success')
    return redirect(url_for('orders', year_id=academic_year_id))


@app.route('/orders/import', methods=['GET', 'POST'])
def orders_import():
    school = School.query.first()
    if not school:
        return redirect(url_for('setup'))

    academic_years = AcademicYear.query.order_by(AcademicYear.name.desc()).all()

    if request.method == 'POST':
        file = request.files.get('file')
        selected_year_id = request.form.get('academic_year_id', type=int)

        if not file or not file.filename.endswith(('.xlsx', '.xls')):
            flash('Загрузите файл Excel (.xlsx)', 'error')
            return redirect(url_for('orders_import'))

        if not selected_year_id:
            flash('Выберите учебный год', 'error')
            return redirect(url_for('orders_import'))

        academic_year = AcademicYear.query.get(selected_year_id)
        if not academic_year:
            flash('Учебный год не найден', 'error')
            return redirect(url_for('orders_import'))

        try:
            import openpyxl
            wb = openpyxl.load_workbook(file, read_only=True)
            ws = wb.active

            orders_data = {}
            skipped_orders = []

            for idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True)):
                if not row or not row[0]:
                    continue

                full_name = str(row[0]).strip()
                birth_date = None
                class_name = str(row[2]).strip() if row[2] else None
                order_date = None

                if row[1]:
                    if hasattr(row[1], 'date'):
                        birth_date = row[1].date()
                    else:
                        birth_date = parse_date(str(row[1]).strip())

                if row[3]:
                    if hasattr(row[3], 'date'):
                        order_date = row[3].date()
                    else:
                        order_date = parse_date(str(row[3]).strip())

                if not full_name or not class_name or not order_date:
                    continue

                if academic_year.auto_create_until and order_date > academic_year.auto_create_until:
                    skipped_orders.append({
                        'full_name': full_name,
                        'class_name': class_name,
                        'order_date': order_date
                    })
                    continue

                if order_date not in orders_data:
                    orders_data[order_date] = []

                orders_data[order_date].append({
                    'full_name': full_name,
                    'birth_date': birth_date,
                    'class_name': class_name
                })

            for order_date, students_list in orders_data.items():
                student_ids = []

                for student_data in students_list:
                    cls = get_or_create_class(school.id, student_data['class_name'])

                    student = Student.query.filter_by(
                        school_id=school.id,
                        full_name=student_data['full_name'],
                        class_id=cls.id
                    ).first()

                    if not student:
                        student = Student(
                            school_id=school.id,
                            class_id=cls.id,
                            full_name=student_data['full_name'],
                            birth_date=student_data['birth_date']
                        )
                        db.session.add(student)
                        db.session.flush()

                    contract = Contract.query.filter_by(student_id=student.id).first()
                    if not contract:
                        contract_number = generate_contract_number(
                            student_data['full_name'],
                            student_data['class_name'],
                            school.school_number or SCHOOL_NUMBER
                        )
                        contract = Contract(
                            student_id=student.id,
                            class_id=cls.id,
                            contract_number=contract_number,
                            sign_date=order_date,
                            status='активный'
                        )
                        db.session.add(contract)
                        db.session.flush()

                    student_ids.append(str(student.id))

                if student_ids:
                    order = Order(
                        school_id=school.id,
                        academic_year_id=academic_year.id,
                        order_number='',
                        order_date=order_date,
                        student_ids=','.join(student_ids),
                        enrollment_date=academic_year.enrollment_date or order_date
                    )
                    db.session.add(order)

            db.session.commit()
            renumber_enrollment_orders(school.id, academic_year.id)

            all_orders = Order.query.filter_by(
                school_id=school.id,
                academic_year_id=academic_year.id
            ).order_by(Order.order_date, Order.id).all()

            messages = []
            if all_orders:
                messages.append(f'Создано приказов: {len(all_orders)}')
            if skipped_orders:
                messages.append(f'Пропущено (дата после {format_date_ru(academic_year.auto_create_until)}): {len(skipped_orders)} учеников. Внесите их вручную.')

            if messages:
                flash(' | '.join(messages), 'success' if all_orders else 'error')
            else:
                flash('Не удалось создать приказы. Проверьте файл.', 'error')

            return redirect(url_for('orders', year_id=academic_year.id))

        except Exception as e:
            flash(f'Ошибка при импорте: {str(e)}', 'error')
            return redirect(url_for('orders_import'))

    return render_template('orders_import.html', academic_years=academic_years)


@app.route('/orders/<int:order_id>/download')
def order_download(order_id):
    update_all_contract_numbers()

    order = Order.query.get_or_404(order_id)
    school = School.query.first()

    student_ids = [int(x) for x in order.student_ids.split(',') if x.strip()]
    students_list = [Student.query.get(sid) for sid in student_ids if Student.query.get(sid)]

    try:
        from docx import Document
        from docx.shared import Pt, Cm
        from docx.enum.text import WD_ALIGN_PARAGRAPH

        doc = Document()

        style = doc.styles['Normal']
        font = style.font
        font.name = 'Times New Roman'
        font.size = Pt(12)

        header_table = doc.add_table(rows=1, cols=2)
        header_table.autofit = False

        left_cell = header_table.rows[0].cells[0]
        left_p = left_cell.paragraphs[0]
        run = left_p.add_run('г. Санкт-Петербург')
        run.font.name = 'Times New Roman'
        run.font.size = Pt(12)

        right_cell = header_table.rows[0].cells[1]
        right_p = right_cell.paragraphs[0]
        right_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        run = right_p.add_run(format_date_ru(order.order_date))
        run.font.name = 'Times New Roman'
        run.font.size = Pt(12)

        doc.add_paragraph()

        title = doc.add_paragraph()
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = title.add_run(f'Приказ № {order.order_number}')
        run.bold = True
        run.font.size = Pt(14)
        run.font.name = 'Times New Roman'

        subtitle = doc.add_paragraph()
        subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = subtitle.add_run('(распоряжение)')
        run.font.name = 'Times New Roman'
        run.font.size = Pt(12)

        subtitle2 = doc.add_paragraph()
        subtitle2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = subtitle2.add_run('о зачислении на обучение')
        run.font.name = 'Times New Roman'
        run.font.size = Pt(12)

        doc.add_paragraph()

        p = doc.add_paragraph()
        run = p.add_run(
            'На основании заключенных договоров с родителями/законными представителями '
            'несовершеннолетнего (далее - Обучающийся)'
        )
        run.font.name = 'Times New Roman'
        run.font.size = Pt(12)

        doc.add_paragraph()

        p = doc.add_paragraph()
        run = p.add_run('Приказываю:')
        run.bold = True
        run.font.name = 'Times New Roman'
        run.font.size = Pt(12)

        first_student = students_list[0] if students_list else None
        class_name = first_student.class_obj.name if first_student and first_student.class_obj else ''
        age_group_text = class_to_age_group_accusative(class_name)

        p = doc.add_paragraph()
        run = p.add_run(
            f'Зачислить с {format_date_ru(order.enrollment_date)} на обучение '
            f'в подразделение №2 школы «АСПЕКТ» «2-я линия» {age_group_text}:'
        )
        run.font.name = 'Times New Roman'
        run.font.size = Pt(12)

        doc.add_paragraph()

        table = doc.add_table(rows=1, cols=3)
        table.style = 'Table Grid'

        hdr = table.rows[0].cells
        hdr[0].text = 'ФИО'
        hdr[1].text = '№ договора'
        hdr[2].text = 'Дата договора'

        for cell in hdr:
            for paragraph in cell.paragraphs:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                for run in paragraph.runs:
                    run.bold = True
                    run.font.name = 'Times New Roman'
                    run.font.size = Pt(12)

        for student in students_list:
            if not student:
                continue

            contract = Contract.query.filter_by(student_id=student.id).first()

            row = table.add_row().cells
            row[0].text = student.full_name
            row[1].text = contract.contract_number if contract else ''
            row[2].text = format_date_ru(contract.sign_date) if contract else ''

            for cell in row:
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.font.name = 'Times New Roman'
                        run.font.size = Pt(12)

        doc.add_paragraph()

        p = doc.add_paragraph()
        run = p.add_run('Обучение осуществлять по адресу: СПб, В.О., 2-я линия, д. 43, лит. В')
        run.font.name = 'Times New Roman'
        run.font.size = Pt(12)

        doc.add_paragraph()
        doc.add_paragraph()

        p = doc.add_paragraph()
        run = p.add_run(f'Руководитель подразделения ____________________ {DIRECTOR_NAME}')
        run.font.name = 'Times New Roman'
        run.font.size = Pt(12)

        buffer = io.BytesIO()
        doc.save(buffer)
        buffer.seek(0)

        filename = f'Приказ_{order.order_number}.docx'
        return send_file(
            buffer,
            as_attachment=True,
            download_name=filename,
            mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        )

    except ImportError:
        flash('Модуль python-docx не установлен', 'error')
        return redirect(url_for('orders'))


# ============================================================
# ============= ПРИКАЗЫ ОБ ОТЧИСЛЕНИИ (О) ====================
# ============================================================

@app.route('/expulsion-orders')
def expulsion_orders():
    school = School.query.first()
    if not school:
        return redirect(url_for('setup'))

    academic_year = get_default_academic_year()

    all_orders = ExpulsionOrder.query.filter_by(school_id=school.id, academic_year_id=academic_year.id) \
        .order_by(ExpulsionOrder.id.desc()).all()

    individual_orders = [o for o in all_orders if not o.is_mass]
    mass_orders = [o for o in all_orders if o.is_mass]

    return render_template('expulsion_orders.html',
                           individual_orders=individual_orders,
                           mass_orders=mass_orders,
                           academic_year=academic_year)


@app.route('/expulsion-orders/create', methods=['GET', 'POST'])
def expulsion_create():
    school = School.query.first()
    if not school:
        return redirect(url_for('setup'))

    academic_year = get_default_academic_year()
    classes = Class.query.filter_by(school_id=school.id).order_by(Class.name).all()

    if request.method == 'POST':
        student_id = request.form.get('student_id', type=int)
        order_date_str = request.form.get('order_date', '').strip()
        expulsion_date_str = request.form.get('expulsion_date', '').strip()

        if not student_id or not order_date_str or not expulsion_date_str:
            flash('Заполните все поля', 'error')
            return redirect(url_for('expulsion_create'))

        order_date = parse_date(order_date_str)
        expulsion_date = parse_date(expulsion_date_str)

        if not order_date or not expulsion_date:
            flash('Неверный формат даты', 'error')
            return redirect(url_for('expulsion_create'))

        student = Student.query.get(student_id)
        if not student:
            flash('Ученик не найден', 'error')
            return redirect(url_for('expulsion_create'))

        contract = Contract.query.filter_by(student_id=student.id).first()
        if not contract:
            contract_number = generate_contract_number(
                student.full_name,
                student.class_obj.name if student.class_obj else '',
                school.school_number or SCHOOL_NUMBER
            )
            contract = Contract(
                student_id=student.id,
                class_id=student.class_id,
                contract_number=contract_number,
                sign_date=date.today(),
                status='отчислен'
            )
            db.session.add(contract)
            db.session.flush()
        else:
            contract.status = 'отчислен'

        order_number = get_next_expulsion_number(school.id, academic_year.id)
        order = ExpulsionOrder(
            school_id=school.id,
            academic_year_id=academic_year.id,
            order_number=order_number,
            order_date=order_date,
            expulsion_date=expulsion_date,
            is_mass=False,
            contract_id=contract.id
        )
        db.session.add(order)
        db.session.commit()

        flash(f'Приказ {order_number} создан', 'success')
        return redirect(url_for('expulsion_view', order_id=order.id))

    return render_template('expulsion_create.html', classes=classes)


@app.route('/api/students-by-class/<int:class_id>')
def api_students_by_class(class_id):
    students = Student.query.filter_by(class_id=class_id).order_by(Student.full_name).all()
    result = [{'id': s.id, 'full_name': s.full_name} for s in students]
    return jsonify(result)


@app.route('/expulsion-orders/<int:order_id>')
def expulsion_view(order_id):
    order = ExpulsionOrder.query.get_or_404(order_id)
    if order.is_mass:
        return redirect(url_for('expulsion_view_mass', order_id=order.id))

    contract = Contract.query.get(order.contract_id) if order.contract_id else None
    student = contract.student if contract else None

    return render_template('expulsion_view.html',
                           order=order,
                           contract=contract,
                           student=student,
                           director=DIRECTOR_NAME)


@app.route('/expulsion-orders/<int:order_id>/edit', methods=['GET', 'POST'])
def expulsion_edit(order_id):
    order = ExpulsionOrder.query.get_or_404(order_id)
    if order.is_mass:
        flash('Массовые приказы нельзя редактировать', 'error')
        return redirect(url_for('expulsion_orders'))

    if request.method == 'POST':
        order_date_str = request.form.get('order_date', '').strip()
        expulsion_date_str = request.form.get('expulsion_date', '').strip()

        order_date = parse_date(order_date_str)
        expulsion_date = parse_date(expulsion_date_str)

        if not order_date or not expulsion_date:
            flash('Неверный формат даты', 'error')
            return redirect(url_for('expulsion_edit', order_id=order.id))

        order.order_date = order_date
        order.expulsion_date = expulsion_date
        db.session.commit()

        flash('Приказ обновлён', 'success')
        return redirect(url_for('expulsion_view', order_id=order.id))

    return render_template('expulsion_edit.html', order=order)


@app.route('/expulsion-orders/<int:order_id>/mass')
def expulsion_view_mass(order_id):
    order = ExpulsionOrder.query.get_or_404(order_id)
    if not order.is_mass:
        return redirect(url_for('expulsion_view', order_id=order.id))

    student_ids = [int(x) for x in (order.student_ids or '').split(',') if x.strip()]
    students_data = []
    for sid in student_ids:
        student = Student.query.get(sid)
        if student:
            contract = Contract.query.filter_by(student_id=student.id).first()
            students_data.append({
                'student': student,
                'contract': contract
            })

    return render_template('expulsion_view_mass.html',
                           order=order,
                           students_data=students_data,
                           director=DIRECTOR_NAME)


@app.route('/expulsion-orders/mass', methods=['POST'])
def mass_expulsion():
    school = School.query.first()
    if not school:
        return redirect(url_for('setup'))

    academic_year = get_default_academic_year()
    classes = Class.query.filter_by(school_id=school.id).order_by(Class.name).all()

    created_orders = []
    for cls in classes:
        active_students = []
        for student in cls.students:
            contract = Contract.query.filter_by(student_id=student.id).first()
            if contract and contract.status == 'активный':
                active_students.append(student)

        if not active_students:
            continue

        order_number = get_next_expulsion_number(school.id, academic_year.id)
        student_ids_str = ','.join(str(s.id) for s in active_students)

        order = ExpulsionOrder(
            school_id=school.id,
            academic_year_id=academic_year.id,
            order_number=order_number,
            order_date=date.today(),
            expulsion_date=date.today(),
            is_mass=True,
            class_id=cls.id,
            student_ids=student_ids_str
        )
        db.session.add(order)

        for student in active_students:
            contract = Contract.query.filter_by(student_id=student.id).first()
            if contract:
                contract.status = 'завершен'

        created_orders.append(order_number)

    db.session.commit()

    if created_orders:
        flash(f'Создано массовых приказов: {len(created_orders)} ({", ".join(created_orders)})', 'success')
    else:
        flash('Нет активных учеников для отчисления', 'error')

    return redirect(url_for('expulsion_orders'))


@app.route('/expulsion-orders/<int:order_id>/delete', methods=['POST'])
def expulsion_delete(order_id):
    order = ExpulsionOrder.query.get_or_404(order_id)

    if not order.is_mass and order.contract_id:
        contract = Contract.query.get(order.contract_id)
        if contract:
            contract.status = 'активный'

    db.session.delete(order)
    db.session.commit()

    flash(f'Приказ {order.order_number} удалён', 'success')
    return redirect(url_for('expulsion_orders'))


@app.route('/expulsion-orders/<int:order_id>/download/word')
def expulsion_download_word(order_id):
    update_all_contract_numbers()

    order = ExpulsionOrder.query.get_or_404(order_id)
    school = School.query.first()

    try:
        from docx import Document
        from docx.shared import Pt, Cm
        from docx.enum.text import WD_ALIGN_PARAGRAPH

        doc = Document()
        style = doc.styles['Normal']
        font = style.font
        font.name = 'Times New Roman'
        font.size = Pt(12)

        if order.is_mass:
            cls = Class.query.get(order.class_id) if order.class_id else None

            title = doc.add_paragraph()
            title.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = title.add_run(f'Приказ № {order.order_number}')
            run.bold = True
            run.font.size = Pt(14)
            run.font.name = 'Times New Roman'

            date_p = doc.add_paragraph()
            date_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = date_p.add_run(f'от {format_date_ru(order.order_date)}')
            run.font.name = 'Times New Roman'

            subtitle = doc.add_paragraph()
            subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = subtitle.add_run('об отчислении обучающихся')
            run.bold = True
            run.font.name = 'Times New Roman'

            doc.add_paragraph()

            p = doc.add_paragraph()
            run = p.add_run(
                'На основании окончания срока действия заключенных договоров '
                'с родителями и (или) законными представителями несовершеннолетних '
                '(далее - Обучающихся)'
            )
            run.font.name = 'Times New Roman'

            doc.add_paragraph()

            p = doc.add_paragraph()
            run = p.add_run('ПРИКАЗЫВАЮ:')
            run.bold = True
            run.font.name = 'Times New Roman'

            class_name = cls.name if cls else 'возрастной группы'
            age_group_text = class_to_age_group(class_name)
            p = doc.add_paragraph()
            run = p.add_run(
                f'Отчислить с {format_date_ru(order.expulsion_date)} с обучения '
                f'в {academic_year_name(order.academic_year_id)} учебном году '
                f'из подразделения «2-ая линия» ЧУ ОО ЦО «АСПЕКТ» '
                f'обучающихся {age_group_text} согласно списку:'
            )
            run.font.name = 'Times New Roman'

            student_ids = [int(x) for x in (order.student_ids or '').split(',') if x.strip()]
            table = doc.add_table(rows=1, cols=4)
            table.style = 'Table Grid'
            hdr = table.rows[0].cells
            hdr[0].text = '№'
            hdr[1].text = 'ФИО'
            hdr[2].text = 'Номер договора'
            hdr[3].text = 'Дата договора'
            for cell in hdr:
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.bold = True
                        run.font.name = 'Times New Roman'

            for idx, sid in enumerate(student_ids, 1):
                student = Student.query.get(sid)
                if not student:
                    continue
                contract = Contract.query.filter_by(student_id=student.id).first()
                row = table.add_row().cells
                row[0].text = str(idx)
                row[1].text = student.full_name
                row[2].text = contract.contract_number if contract else ''
                row[3].text = format_date_ru(contract.sign_date) if contract else ''
                for cell in row:
                    for paragraph in cell.paragraphs:
                        for run in paragraph.runs:
                            run.font.name = 'Times New Roman'
                            run.font.size = Pt(12)

            doc.add_paragraph()

            p = doc.add_paragraph()
            run = p.add_run(f'Руководитель подразделения                 {DIRECTOR_NAME}')
            run.font.name = 'Times New Roman'

        else:
            contract = Contract.query.get(order.contract_id) if order.contract_id else None
            student = contract.student if contract else None
            cls = contract.class_obj if contract else None

            title = doc.add_paragraph()
            title.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = title.add_run(f'Приказ № {order.order_number}')
            run.bold = True
            run.font.size = Pt(14)
            run.font.name = 'Times New Roman'

            date_p = doc.add_paragraph()
            date_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = date_p.add_run(f'от {format_date_ru(order.order_date)}')
            run.font.name = 'Times New Roman'

            subtitle = doc.add_paragraph()
            subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = subtitle.add_run('об отчислении обучающегося')
            run.bold = True
            run.font.name = 'Times New Roman'

            doc.add_paragraph()

            p = doc.add_paragraph()
            run = p.add_run(
                'На основании заявления родителей (законных представителей) '
                'несовершеннолетнего'
            )
            run.font.name = 'Times New Roman'

            doc.add_paragraph()

            p = doc.add_paragraph()
            run = p.add_run('ПРИКАЗЫВАЮ:')
            run.bold = True
            run.font.name = 'Times New Roman'

            p = doc.add_paragraph()
            run = p.add_run(
                f'1. Отчислить с {format_date_ru(order.expulsion_date)} с обучения '
                f'из подразделения «2-ая линия» ЧУ ОО ЦО «АСПЕКТ» '
                f'следующего Обучающегося:'
            )
            run.font.name = 'Times New Roman'

            table = doc.add_table(rows=2, cols=4)
            table.style = 'Table Grid'
            hdr = table.rows[0].cells
            hdr[0].text = 'Возрастная группа'
            hdr[1].text = 'ФИО'
            hdr[2].text = 'Номер договора'
            hdr[3].text = 'Дата договора'
            for cell in hdr:
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.bold = True
                        run.font.name = 'Times New Roman'

            row = table.rows[1].cells
            row[0].text = cls.name if cls else ''
            row[1].text = student.full_name if student else ''
            row[2].text = contract.contract_number if contract else ''
            row[3].text = format_date_ru(contract.sign_date) if contract else ''
            for cell in row:
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.font.name = 'Times New Roman'
                        run.font.size = Pt(12)

            doc.add_paragraph()

            p = doc.add_paragraph()
            if contract:
                run = p.add_run(
                    f'2. Расторгнуть договор об образовании №{contract.contract_number} '
                    f'от {format_date_ru(contract.sign_date)} '
                    f'с {format_date_ru(order.expulsion_date)}.'
                )
            else:
                run = p.add_run('2. Расторгнуть договор об образовании.')
            run.font.name = 'Times New Roman'

            doc.add_paragraph()

            p = doc.add_paragraph()
            run = p.add_run(f'Руководитель подразделения                 {DIRECTOR_NAME}')
            run.font.name = 'Times New Roman'

        buffer = io.BytesIO()
        doc.save(buffer)
        buffer.seek(0)

        filename = f'Приказ_{order.order_number}.docx'
        return send_file(
            buffer,
            as_attachment=True,
            download_name=filename,
            mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        )

    except ImportError:
        flash('Модуль python-docx не установлен', 'error')
        return redirect(url_for('expulsion_orders'))


# ============================================================
# ============= СПРАВОЧНИКИ ==================================
# ============================================================

@app.route('/teachers', methods=['GET', 'POST'])
def teachers():
    school = School.query.first()
    if not school:
        return redirect(url_for('setup'))

    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        if not full_name:
            flash('Укажите ФИО учителя', 'error')
            return redirect(url_for('teachers'))

        teacher = Teacher(school_id=school.id, full_name=full_name)
        db.session.add(teacher)
        db.session.commit()
        flash(f'Учитель {full_name} добавлен', 'success')
        return redirect(url_for('teachers'))

    teachers_list = Teacher.query.filter_by(school_id=school.id).order_by(Teacher.full_name).all()
    return render_template('teachers.html', teachers=teachers_list)


@app.route('/teachers/delete/<int:teacher_id>', methods=['POST'])
def teachers_delete(teacher_id):
    teacher = Teacher.query.get_or_404(teacher_id)
    db.session.delete(teacher)
    db.session.commit()
    flash('Учитель удалён', 'success')
    return redirect(url_for('teachers'))


@app.route('/psychologists', methods=['GET', 'POST'])
def psychologists():
    school = School.query.first()
    if not school:
        return redirect(url_for('setup'))

    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        if not full_name:
            flash('Укажите ФИО психолога', 'error')
            return redirect(url_for('psychologists'))

        psychologist = Psychologist(school_id=school.id, full_name=full_name)
        db.session.add(psychologist)
        db.session.commit()
        flash(f'Психолог {full_name} добавлен', 'success')
        return redirect(url_for('psychologists'))

    psychologists_list = Psychologist.query.filter_by(school_id=school.id) \
        .order_by(Psychologist.full_name).all()
    return render_template('psychologists.html', psychologists=psychologists_list)


@app.route('/psychologists/delete/<int:psychologist_id>', methods=['POST'])
def psychologists_delete(psychologist_id):
    psychologist = Psychologist.query.get_or_404(psychologist_id)
    db.session.delete(psychologist)
    db.session.commit()
    flash('Психолог удалён', 'success')
    return redirect(url_for('psychologists'))


# ============================================================
# ============= АДМИНИСТРАТИВНЫЕ МАРШРУТЫ ====================
# ============================================================

@app.route('/admin/update-contract-numbers', methods=['POST'])
def update_contract_numbers():
    school = School.query.first()
    if not school:
        flash('Школа не настроена', 'error')
        return redirect(url_for('index'))

    update_all_contract_numbers()

    flash(f'Номера договоров обновлены', 'success')
    return redirect(url_for('index'))


# ============================================================
# ============= ЗАПУСК ПРИЛОЖЕНИЯ ============================
# ============================================================

if __name__ == '__main__':
    ensure_schema()
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)
else:
    ensure_schema()