import json
import os
from openai import OpenAI
from typing import Dict, Any

class LLMService:
    def __init__(self):
        # the newest OpenAI model is "gpt-5" which was released August 7, 2025.
        # do not change this unless explicitly requested by the user
        self.model = "gpt-5"
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.client = None
        
        if self.api_key:
            self.client = OpenAI(api_key=self.api_key)
        else:
            print("Warning: OPENAI_API_KEY not provided. LLM features will be disabled.")
    
    def update_api_key(self, api_key: str):
        """Update the OpenAI API key and reinitialize the client"""
        self.api_key = api_key
        self.client = OpenAI(api_key=self.api_key)
    
    def test_connection(self) -> Dict[str, Any]:
        """Test OpenAI API connection"""
        if not self.client:
            return {"status": "error", "message": "OpenAI API key not configured"}
            
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": "Hello"}],
                max_tokens=5
            )
            return {"status": "connected", "message": "OpenAI API connection successful"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def generate_sql_query(self, user_question: str, schema_info: Dict[str, Any]) -> Dict[str, Any]:
        """Generate SQL query from natural language question"""
        if not self.client:
            return {'error': 'OpenAI API key not configured. Please add your API key to enable AI-powered query generation.'}
            
        try:
            # Format schema information for the prompt
            schema_description = self._format_schema_for_prompt(schema_info)
            
            system_prompt = f"""You are an expert SQL query generator for Microsoft SQL Server. Your task is to convert natural language questions into valid SQL queries.

Database Schema:
{schema_description}

Guidelines:
1. Generate only valid Microsoft SQL Server T-SQL syntax
2. Use proper table and column names from the schema
3. Include appropriate WHERE clauses for filtering
4. Use JOINs when multiple tables are needed
5. Add ORDER BY for better result presentation when appropriate
6. Limit results to reasonable numbers (use TOP clause)
7. Handle date/time queries appropriately
8. Use aggregate functions (COUNT, SUM, AVG, etc.) when appropriate
9. Always qualify column names with table aliases when using JOINs
10. Return results in JSON format with 'query' and 'explanation' fields

Respond with JSON in this exact format:
{{"query": "SELECT ...", "explanation": "This query..."}}"""

            user_prompt = f"Convert this question to SQL: {user_question}"
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.1,
                max_tokens=1000
            )
            
            content = response.choices[0].message.content
            if not content:
                return {'error': 'Empty response from LLM'}
            result = json.loads(content)
            
            # Validate that required fields are present
            if 'query' not in result:
                return {'error': 'Generated response missing SQL query'}
            
            return {
                'query': result['query'].strip(),
                'explanation': result.get('explanation', 'SQL query generated from natural language.')
            }
            
        except json.JSONDecodeError as e:
            return {'error': f'Failed to parse LLM response as JSON: {str(e)}'}
        except Exception as e:
            return {'error': f'Failed to generate SQL query: {str(e)}'}
    
    def _format_schema_for_prompt(self, schema_info: Dict[str, Any]) -> str:
        """Format schema information for LLM prompt"""
        schema_text = ""
        
        for schema_name, tables in schema_info.items():
            schema_text += f"\nSchema: {schema_name}\n"
            
            for table_name, table_info in tables.items():
                schema_text += f"\nTable: {schema_name}.{table_name}\n"
                schema_text += "Columns:\n"
                
                for column in table_info['columns']:
                    pk_indicator = " (PRIMARY KEY)" if column['is_primary_key'] else ""
                    nullable = "NULL" if column['nullable'] else "NOT NULL"
                    default_val = f" DEFAULT {column['default']}" if column['default'] else ""
                    
                    schema_text += f"  - {column['name']}: {column['type']} {nullable}{default_val}{pk_indicator}\n"
                
                if table_info['primary_keys']:
                    schema_text += f"Primary Keys: {', '.join(table_info['primary_keys'])}\n"
        
        return schema_text
