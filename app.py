
from flask import Flask, request, jsonify, send_from_directory, render_template
import os
import traceback
import owncode
from flask_cors import CORS
from dotenv import load_dotenv
import io
from flask import send_file
# Load .env
load_dotenv()

app = Flask(__name__, static_folder="static", template_folder=".")
CORS(app)

DB_SERVER = os.getenv("DB_SERVER")
DB_NAME = os.getenv("DB_NAME")
from owncode import init_db

DB_ENGINE = init_db(DB_SERVER, DB_NAME)
print(f"Connected to DB: {DB_NAME} at {DB_SERVER}")

# Cache schema + suggested questions at startup
table_info = owncode.get_tables_and_columns(DB_SERVER, DB_NAME)
print("Fetched table info:")
suggested_questions = owncode.generate_suggested_questions(table_info)

@app.route("/")
def index():
    return send_from_directory(".", "static/index.html")

@app.route("/favicon.ico")
def favicon():
    return send_from_directory(".", "favicon.ico")

@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "healthy"})

@app.route("/api/schema", methods=["GET"])
def schema():
    try:
        return jsonify({"schema": table_info})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/suggested-questions", methods=["GET"])
def get_suggested_questions():
    return jsonify({"questions": suggested_questions})

@app.route("/api/chat", methods=["POST"])
def chat():
    try:
        data = request.get_json()
        user_question = data.get("message", "").strip()

        if not user_question:
            return jsonify({"error": "Message cannot be empty"}), 400

        sql_query = owncode.get_gemini_sql(user_question, table_info)
        df = owncode.read_sql_query(sql_query)
        if df.empty:
            print("Empty DataFrame returned")
            clarification = owncode.get_clarification_message(
                user_question, sql_query, table_info
            )
            return jsonify({
                "answer": clarification,
                "sql_query": sql_query,
                "results": [],
                "columns": [],
                "chart_metadata": None
            }), 200


        df = owncode.enrich_with_names(df, DB_SERVER, DB_NAME)
        chart_metadata = owncode.generate_chart_metadata(df)
        print("Generated SQL:", sql_query)
        if df.empty:
            return jsonify({"error": "No data returned", "sql_query": sql_query}), 200

        nl_answer = owncode.dataframe_to_nl(user_question, df)
        print("NL Answer:", nl_answer)

        return jsonify({
            "sql_query": sql_query,
            "answer": nl_answer,
            "results": df.to_dict(orient="records"),
            "columns": list(df.columns),
            "chart_metadata": chart_metadata
        })

    except Exception as e:
        print(traceback.format_exc())
        return jsonify({"error": str(e)}), 500


@app.route("/api/export-csv", methods=["POST"])
def export_csv():
    try:
        data = request.get_json()
        sql_query = data.get("sql_query")

        if not sql_query:
            return jsonify({"error": "SQL query required"}), 400

        df = owncode.read_sql_query(sql_query)
        df = owncode.enrich_with_names(df, DB_SERVER, DB_NAME)

        if df.empty:
            return jsonify({"error": "No data to export"}), 200

        output = io.StringIO()
        df.to_csv(output, index=False)
        output.seek(0)

        return send_file(
            io.BytesIO(output.getvalue().encode()),
            mimetype="text/csv",
            as_attachment=True,
            download_name="results.csv"
        )
    except Exception as e:
        print(traceback.format_exc())
        return jsonify({"error": str(e)}), 500



if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)







# from flask import Flask, request, jsonify, send_from_directory
# from flask_cors import CORS
# import json
# import traceback
# from database import DatabaseManager
# from llm_service import LLMService
# from query_validator import QueryValidator

# app = Flask(__name__)
# CORS(app)

# # Initialize services
# db_manager = DatabaseManager()
# llm_service = LLMService()
# query_validator = QueryValidator()

# # Store API key in memory for this session
# current_api_key = None

# @app.route('/')
# def index():
#     return send_from_directory('static', 'index.html')

# @app.route('/static/<path:filename>')
# def static_files(filename):
#     return send_from_directory('static', filename)

# @app.route('/api/set-api-key', methods=['POST'])
# def set_api_key():
#     global current_api_key
#     try:
#         data = request.get_json()
#         api_key = data.get('api_key', '').strip()
        
#         if not api_key:
#             return jsonify({
#                 'error': 'API key cannot be empty',
#                 'type': 'validation_error'
#             }), 400
        
#         # Update the LLM service with new API key
#         llm_service.update_api_key(api_key)
#         current_api_key = api_key
        
#         # Test the connection
#         test_result = llm_service.test_connection()
        
#         return jsonify({
#             'success': True,
#             'status': test_result['status'],
#             'message': test_result['message']
#         })
        
#     except Exception as e:
#         print(f"Error setting API key: {str(e)}")
#         return jsonify({
#             'error': 'Failed to set API key',
#             'type': 'server_error'
#         }), 500

# @app.route('/api/chat', methods=['POST'])
# def chat():
#     try:
#         data = request.get_json()
#         user_message = data.get('message', '').strip()
        
#         if not user_message:
#             return jsonify({
#                 'error': 'Message cannot be empty',
#                 'type': 'validation_error'
#             }), 400

#         # Get database schema for context
#         schema_info = db_manager.get_schema_info()
#         if not schema_info:
#             return jsonify({
#                 'error': 'Unable to retrieve database schema. Please check database connection.',
#                 'type': 'database_error'
#             }), 500

#         # Generate SQL query using LLM
#         sql_result = llm_service.generate_sql_query(user_message, schema_info)
        
#         if 'error' in sql_result:
#             return jsonify({
#                 'error': sql_result['error'],
#                 'type': 'llm_error'
#             }), 400

#         sql_query = sql_result['query']
#         explanation = sql_result.get('explanation', '')

#         # Validate the generated SQL query
#         validation_result = query_validator.validate_query(sql_query)
#         if not validation_result['is_valid']:
#             return jsonify({
#                 'error': f"Generated query failed validation: {validation_result['reason']}",
#                 'type': 'validation_error',
#                 'generated_query': sql_query
#             }), 400

#         # Execute the query
#         query_result = db_manager.execute_query(sql_query)
        
#         if 'error' in query_result:
#             return jsonify({
#                 'error': query_result['error'],
#                 'type': 'execution_error',
#                 'generated_query': sql_query
#             }), 400

#         # Format response
#         response = {
#             'sql_query': sql_query,
#             'explanation': explanation,
#             'results': query_result['data'],
#             'columns': query_result['columns'],
#             'row_count': len(query_result['data']),
#             'execution_time': query_result.get('execution_time', 0)
#         }

#         return jsonify(response)

#     except Exception as e:
#         print(f"Unexpected error in chat endpoint: {str(e)}")
#         print(traceback.format_exc())
#         return jsonify({
#             'error': 'An unexpected error occurred while processing your request.',
#             'type': 'server_error'
#         }), 500

# @app.route('/api/schema', methods=['GET'])
# def get_schema():
#     try:
#         schema_info = db_manager.get_schema_info()
#         if not schema_info:
#             return jsonify({
#                 'error': 'Unable to retrieve database schema',
#                 'type': 'database_error'
#             }), 500
        
#         return jsonify({'schema': schema_info})
    
#     except Exception as e:
#         print(f"Error getting schema: {str(e)}")
#         return jsonify({
#             'error': 'Failed to retrieve database schema',
#             'type': 'server_error'
#         }), 500

# @app.route('/api/health', methods=['GET'])
# def health_check():
#     try:
#         # Test database connection
#         db_status = db_manager.test_connection()
        
#         # Test LLM service
#         llm_status = llm_service.test_connection()
        
#         return jsonify({
#             'status': 'healthy',
#             'database': db_status,
#             'llm_service': llm_status
#         })
    
#     except Exception as e:
#         return jsonify({
#             'status': 'unhealthy',
#             'error': str(e)
#         }), 500

# if __name__ == '__main__':
#     print("Starting Database Chat Application...")
#     print("Application will be available at: http://localhost:5000")
#     app.run(host='0.0.0.0', port=5000, debug=True)
