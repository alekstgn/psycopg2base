import os
import random
import psycopg2
from dotenv import load_dotenv

# Загружаем переменные окружения из .env файла
load_dotenv()

# Получаем параметры подключения из переменных окружения
DB_HOST = os.getenv('DB_HOST')
DB_PORT = os.getenv('DB_PORT')
DB_NAME = os.getenv('DB_NAME')
DB_USER = os.getenv('DB_USER')
DB_PASSWORD = os.getenv('DB_PASSWORD')

# Инициализируем переменную для соединения
conn = None
cursor = None

try:
    # Подключаемся к базе данных
    conn = psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD
    )
    
    # Создаем курсор для выполнения запросов
    cursor = conn.cursor()
    
    # Получаем структуру таблицы для понимания колонок
    cursor.execute("""
        SELECT column_name, data_type, column_default
        FROM information_schema.columns 
        WHERE table_name = 'usings'
        ORDER BY ordinal_position
    """)
    columns_info = cursor.fetchall()
    
    # Формируем список колонок и их типов
    column_names_list = [col[0] for col in columns_info]
    column_types = {col[0]: col[1] for col in columns_info}
    column_defaults = {col[0]: col[2] for col in columns_info}
    
    # Определяем колонки для вставки
    # Включаем id только если у него нет значения по умолчанию
    insert_columns = []
    need_id = False
    id_column = None
    start_id = 1  # Значение по умолчанию
    
    for col in column_names_list:
        if 'id' in col.lower():
            id_column = col
            # Если у id нет значения по умолчанию, нужно его включить
            if column_defaults.get(col) is None:
                need_id = True
                insert_columns.append(col)
        else:
            insert_columns.append(col)
    
    # Удаляем записи с именами, содержащими "Тест"
    name_column = None
    for col in column_names_list:
        if 'name' in col.lower():
            name_column = col
            break
    
    if name_column:
        cursor.execute(f"DELETE FROM usings WHERE {name_column} LIKE 'Тест%'")
        deleted_count = cursor.rowcount
        if deleted_count > 0:
            conn.commit()
            print(f"Удалено {deleted_count} записей с именами типа 'Тест'\n")
    
    # Если нужно генерировать id, получаем максимальное значение
    if need_id and id_column:
        cursor.execute(f"SELECT COALESCE(MAX({id_column}), 0) FROM usings")
        max_id = cursor.fetchone()[0]
        start_id = max_id + 1
    
    if len(insert_columns) >= 1:
        # Список случайных имен
        random_names = [
            'Александр', 'Мария', 'Дмитрий', 'Анна', 'Сергей', 'Елена', 'Андрей', 'Ольга',
            'Иван', 'Наталья', 'Михаил', 'Татьяна', 'Алексей', 'Екатерина', 'Владимир', 'Ирина',
            'Николай', 'Светлана', 'Павел', 'Юлия', 'Роман', 'Анастасия', 'Артем', 'Марина',
            'Максим', 'Виктория', 'Игорь', 'Евгения', 'Олег', 'Людмила', 'Денис', 'Валентина'
        ]
        
        # Генерируем тестовые данные на основе типов колонок
        test_data = []
        for i in range(1, 6):
            row_data = []
            for col in insert_columns:
                col_type = column_types.get(col, '')
                # Если это id колонка, генерируем следующий id
                if col == id_column and need_id:
                    row_data.append(start_id + i - 1)
                elif 'int' in col_type or 'real' in col_type or 'numeric' in col_type or 'double' in col_type:
                    # Числовое поле - генерируем случайный возраст от 18 до 80
                    if 'age' in col.lower():
                        # Явно преобразуем в int, чтобы избежать .0 для real типов
                        row_data.append(int(random.randint(18, 80)))
                    else:
                        # Для других числовых полей используем случайное число
                        row_data.append(int(random.randint(1, 100)))
                elif 'char' in col_type or 'text' in col_type or 'varchar' in col_type:
                    # Текстовое поле - используем случайное имя
                    if 'name' in col.lower():
                        row_data.append(random.choice(random_names))
                    else:
                        # Для других текстовых полей используем случайное имя
                        row_data.append(random.choice(random_names))
                else:
                    # По умолчанию строка - случайное имя
                    row_data.append(random.choice(random_names))
            test_data.append(tuple(row_data))
        
        placeholders = ', '.join(['%s'] * len(insert_columns))
        columns_str = ', '.join(insert_columns)
        
        inserted_count = 0
        for data in test_data:
            try:
                cursor.execute(f"INSERT INTO usings ({columns_str}) VALUES ({placeholders})", data)
                inserted_count += 1
            except psycopg2.Error as insert_error:
                print(f"Ошибка при вставке: {insert_error}")
                conn.rollback()  # Откатываем транзакцию при ошибке
                break
        
        # Сохраняем изменения только если были успешные вставки
        if inserted_count > 0:
            conn.commit()
            print(f"Вставлено {inserted_count} тестовых записей\n")
    else:
        print("Внимание: не удалось определить структуру таблицы для автоматической вставки")
        print("Колонки таблицы:", column_names_list)
    
    # Перенумеровываем id от 1
    if id_column:
        try:
            # Безопасный способ: сначала устанавливаем отрицательные значения, потом положительные
            # Это избегает конфликтов с первичным ключом
            cursor.execute(f"""
                WITH numbered AS (
                    SELECT {id_column}, ROW_NUMBER() OVER (ORDER BY {id_column}) as new_id
                    FROM usings
                )
                UPDATE usings u
                SET {id_column} = -n.new_id
                FROM numbered n
                WHERE u.{id_column} = n.{id_column}
            """)
            conn.commit()
            
            # Теперь обновляем на положительные значения
            cursor.execute(f"""
                UPDATE usings
                SET {id_column} = -{id_column}
            """)
            updated_count = cursor.rowcount
            if updated_count > 0:
                conn.commit()
                print(f"Перенумеровано {updated_count} записей (id от 1)\n")
        except psycopg2.Error as reorder_error:
            print(f"Предупреждение при перенумерации id: {reorder_error}")
            conn.rollback()
    
    # Выполняем SELECT запрос
    cursor.execute("SELECT * FROM usings")
    
    # Получаем все строки
    rows = cursor.fetchall()
    
    # Получаем названия колонок
    column_names = [desc[0] for desc in cursor.description]
    
    # Печатаем заголовки колонок
    print(" | ".join(column_names))
    print("-" * (len(" | ".join(column_names)) + 10))
    
    # Печатаем каждую строку
    for row in rows:
        # Форматируем значения: для числовых полей убираем .0
        formatted_row = []
        for idx, value in enumerate(row):
            if isinstance(value, float) and value.is_integer():
                formatted_row.append(str(int(value)))
            else:
                formatted_row.append(str(value))
        print(" | ".join(formatted_row))
    
    print(f"\nВсего строк: {len(rows)}")
    
except psycopg2.Error as e:
    print(f"Ошибка при работе с базой данных: {e}")
    if conn:
        conn.rollback()
    
except Exception as e:
    print(f"Произошла ошибка: {e}")
    if conn:
        conn.rollback()
    
finally:
    # Закрываем курсор и соединение
    if cursor:
        cursor.close()
        print("Курсор закрыт")
    
    if conn:
        conn.close()
        print("Соединение с базой данных закрыто")

