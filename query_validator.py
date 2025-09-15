import re
from typing import Dict, List, Any, Optional

class QueryValidator:
    def __init__(self):
        # Define dangerous SQL patterns that should be blocked
        self.dangerous_patterns = [
            r'\bDROP\s+TABLE\b',
            r'\bDROP\s+DATABASE\b',
            r'\bDELETE\s+FROM\b',
            r'\bTRUNCATE\s+TABLE\b',
            r'\bUPDATE\s+.*\s+SET\b',
            r'\bINSERT\s+INTO\b',
            r'\bALTER\s+TABLE\b',
            r'\bCREATE\s+TABLE\b',
            r'\bEXEC\s*\(',
            r'\bEXECUTE\s*\(',
            r'\bxp_cmdshell\b',
            r'\bsp_configure\b',
            r'\bOPENROWSET\b',
            r'\bOPENQUERY\b',
            r'\bBULK\s+INSERT\b'
        ]
        
        # Allowed SELECT patterns
        self.allowed_patterns = [
            r'^\s*SELECT\b',
            r'^\s*WITH\b.*SELECT\b'
        ]
    
    def validate_query(self, sql_query: str) -> Dict[str, Any]:
        """Validate SQL query for safety and correctness"""
        if not sql_query or not sql_query.strip():
            return {
                'is_valid': False,
                'reason': 'Query cannot be empty'
            }
        
        # Remove comments and normalize whitespace
        cleaned_query = self._clean_query(sql_query)
        
        # Check if query starts with allowed patterns
        if not self._is_allowed_query_type(cleaned_query):
            return {
                'is_valid': False,
                'reason': 'Only SELECT and WITH queries are allowed'
            }
        
        # Check for dangerous patterns
        dangerous_match = self._contains_dangerous_patterns(cleaned_query)
        if dangerous_match:
            return {
                'is_valid': False,
                'reason': f'Query contains prohibited operation: {dangerous_match}'
            }
        
        # Basic syntax validation
        syntax_check = self._basic_syntax_validation(cleaned_query)
        if not syntax_check['is_valid']:
            return syntax_check
        
        return {
            'is_valid': True,
            'reason': 'Query passed validation'
        }
    
    def _clean_query(self, sql_query: str) -> str:
        """Clean and normalize SQL query"""
        # Remove single-line comments
        sql_query = re.sub(r'--.*$', '', sql_query, flags=re.MULTILINE)
        
        # Remove multi-line comments
        sql_query = re.sub(r'/\*.*?\*/', '', sql_query, flags=re.DOTALL)
        
        # Normalize whitespace
        sql_query = ' '.join(sql_query.split())
        
        return sql_query.strip()
    
    def _is_allowed_query_type(self, sql_query: str) -> bool:
        """Check if query type is allowed"""
        sql_upper = sql_query.upper()
        
        for pattern in self.allowed_patterns:
            if re.match(pattern, sql_upper, re.IGNORECASE):
                return True
        
        return False
    
    def _contains_dangerous_patterns(self, sql_query: str) -> Optional[str]:
        """Check for dangerous SQL patterns"""
        sql_upper = sql_query.upper()
        
        for pattern in self.dangerous_patterns:
            if re.search(pattern, sql_upper, re.IGNORECASE):
                return pattern.replace(r'\b', '').replace(r'\s+', ' ')
        
        return None
    
    def _basic_syntax_validation(self, sql_query: str) -> Dict[str, Any]:
        """Perform basic SQL syntax validation"""
        # Check for balanced parentheses
        if sql_query.count('(') != sql_query.count(')'):
            return {
                'is_valid': False,
                'reason': 'Unbalanced parentheses in query'
            }
        
        # Check for balanced quotes
        single_quotes = sql_query.count("'")
        if single_quotes % 2 != 0:
            return {
                'is_valid': False,
                'reason': 'Unbalanced single quotes in query'
            }
        
        # Check for basic SELECT structure
        sql_upper = sql_query.upper()
        if 'SELECT' in sql_upper:
            select_pos = sql_upper.find('SELECT')
            from_pos = sql_upper.find('FROM', select_pos)
            
            if from_pos == -1:
                # Allow SELECT without FROM for calculated values
                pass
            elif from_pos <= select_pos:
                return {
                    'is_valid': False,
                    'reason': 'Invalid SELECT statement structure'
                }
        
        return {
            'is_valid': True,
            'reason': 'Basic syntax validation passed'
        }
