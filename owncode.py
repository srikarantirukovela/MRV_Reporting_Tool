import os
import re
import pyodbc
import pandas as pd
import google.generativeai as genai
from dotenv import load_dotenv
load_dotenv()
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))

# Restrict which tables can be queried
ALLOWED_TABLES = [
    "vw_Facility",
    "vw_GHG_Emissions",
    "vw_AQP_Emissions",
    "vw_Facility_Sector_Config",
    "vw_Facility_Emissions_Summary",

    # "CalculatedEmissions",
    # "CalculatedEmissionsAQP",
    # "Facility",
    # "EmissionsDataEntry",
    # "Facility_Sector_Details",
    "AluminiumDefaultAnodeProperties",
    "AluminiumDefaultCombustionProperties",
    "AluminiumDefaultEmissionFactors",
    "AluminiumT2PrimaryEmissionFactorsAQP",
    "AluminiumT2SecondaryEmissionFactorsAQP",
    "AluminiumTechnology",
    "AmmoniaEmissionFactors",
    "AQPCategories",
    "AviationEmissionData",
    "AviationEmissionDefaultMasterData",
    "AviationEmissionFactorData",
    "BiologicalEmissionFactors",
    "BiologicalEmissionFactorsAQP",
    "CarbonBlackCH4EmissionFactorsT1",
    "CarbonBlackCO2EmissionFactorsT1",
    "Category",
    "CementCarbonateEmissionFactors",
    "Co2EquiType",
    "CO2EquiGases",
    "Co2Equivalent",
    "ConstructionPm10EmissionFactor",
    "CountryLevelEmissionFactors",
    "DefaultEmissionFactors",
    "DefaultSoderbergEmissions",
    "DirectN2OManureSolidRegDetails",
    "DistributionOfOilT1AQPEmissionFactors",
    "DistributionOfOilT2AQPEmissionFactors",
    "DomesticIncomeGroups",
    "DomesticWastewaterPathwaySystem",
    "FuelManagerNew",
    "FuelUnits",
    "Gases",
    "GasGroups",
    "GHGAQPCategories",
    "GHGCategories",
    "IncinerateMSWComposition",
    "IncinerateWasteEmissionFactors",
    "IndustrialWastewaterIndustrySector",
    "IndustrialWastewaterIndustrySectorEmissionDetails",
    "IndustrialWastewaterPathwaySystem",
    "IronAndSteelIppuEmissionfactors",
    "LivestockCategory_ManureType_AQP",
    "LivestockManureEmission_AQP",
    "ManagedWasteT1SiteTypeCorrectionFactorGHG",
    "ManagedWasteT1WasteCompositionGHG",
    "ManagedWasteT1WasteTypeDOCfGHG",
    "Manure_Emission_Factor_CH4",
    "Manure_Management_N2OSpeciesSystemEF",
    "Manure_Management_Systems",
    "Manure_N2O_Emission_Factors",
    "Manure_N2O_Emission_Factors_Soil",
    "Manure_N2OLivestock_Data",
    "Manure_Species_Livestock_Category",
    "Manure_Species_Livestock_CategoryAQP",
    "Manure_Type_AQP",
    "ManureMgmtCategories",
    "ManureMgmtProductionTypes",
    "ManureMgmtSubCategories",
    "ManureMgmtT1Categories",
    "NavigationEmissionsData",
    "NavigationEngineTypes",
    "NavigationShipType",
    "OffRoadEmissionFactors",
    "OilandGasCategories",
    "OilandGasEmissionSources",
    "OilandGasSubCategories",
    "OilandGasT1EmissionFactors",
    "OilandGasT2EmissionFactors",
    "OthersEmissionsFactors",
    "Permission",
    "PlantTechnologies",
    "PowerGenerationEmissionFactors",
    "RailwayEmissionsFactors",
    "RailwaysLocomotiveTypes",
    "RoadTransportAQPVehicleCategories",
    "RoadTransportEmissionsData",
    "RoadVehicleControlTechnologies",
    "Role",
    "RolePermission",
    "SolidWasteOnLandT1EmissionFactors",
    "SteamCrackingEthyleneCO2EmissionFactorsT1",
    "SubCategoriesMasterData",
    "T1AluminiumEmissionFactorsAQP",
    "T1CementEmissionFactorsAQP",
    "T1IncinerateWasteEmissionFactorsAQP",
    "T1IronAndSteelEmissionFactorsAQP",
    "T1WasteWaterEmissionFactorsAQP",
    "T2_Aluminum_emission_coefficients_GHG",
    "T2CommercialApplianceTechnologyTypes",
    "T2CommercialApplianceType",
    "T2CommercialSourceTechnologyTypes",
    "T2CommercialSourceTypes",
    "T2CommercialTypesofSolidBiomass",
    "T2IronandSteelAQPEmissionFactors",
    "T2OilAndNaturalGasEmissionSourceAQP",
    "TBL_Mail_Settings",
    "TenantRolePermissions",
    "TenantRoles",
    "TenantUserRoles",
    "Tier1AQPEmissionFactors",
    "Tier1EmissionFactors",
    "Tier2AQPEmissionFactors",
    "Tier2EmissionFactors",
    "Tire2GHGIronAndSteelEmissionFactor",
    "UreaEmissionFactors",
    "UreaT1AQPEmissionFactors",
    "User_MFASettings"
]


# -------------------------------
# DB Schema Utilities
# -------------------------------
def get_tables_and_columns(server, database):
    """
    Returns a dictionary of {table: [columns]} for allowed tables.
    """
    conn_str = (
        f"DRIVER={{ODBC Driver 17 for SQL Server}};"
        f"SERVER={server};"
        f"DATABASE={database};"
        "Trusted_Connection=yes;"
    )
    conn = pyodbc.connect(conn_str)
    cur = conn.cursor()

    table_info = {}
    for table in ALLOWED_TABLES:
        cur.execute(
            f"SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME='{table}'"
        )
        columns = [row.COLUMN_NAME for row in cur.fetchall()]
        table_info[table] = columns

    conn.close()
    return table_info

CHAT_HISTORY = [] 
def add_to_history(role, content, max_len=10):
    """
    Append new message to history and keep only last max_len entries.
    """
    global CHAT_HISTORY
    CHAT_HISTORY.append({"role": role, "content": content})
    CHAT_HISTORY = CHAT_HISTORY[-max_len:] 

# -------------------------------
# SQL Generation + Sanitization
# -------------------------------
def sanitize_sql_query(query: str) -> str:
    """
    Removes markdown fences, trims, and blocks unsafe terms.
    """
    query = re.sub(r"```[a-zA-Z]*", "", query)
    query = query.replace("```", "")
    query = query.strip()

    invalid_terms = ["sqlite_master", "sqlite_sequence"]
    for term in invalid_terms:
        if term in query.lower():
            raise ValueError(f"Invalid reference to {term} in the query.")

    return query


def get_gemini_sql(question, table_info):
    """
    Converts a natural language question into a SQL Server query using Gemini.
    """
    schema_info = "\n".join(
        [f"Table: [{table}], Columns: [{', '.join(columns)}]"
         for table, columns in table_info.items()]
    )

    # prepare history text from stored array
    history_text = "\n".join(
        [f"{msg['role'].capitalize()}: {msg['content']}" for msg in CHAT_HISTORY[-10:]]
    )

    prompt = f"""
    You are the MRV Reporting SQL Assistant.
    Your role is to convert English questions into SQL queries for Microsoft SQL Server.
    ONLY use the following tables and their columns:
    Available schema:
    {schema_info}

    Conversation so far:
    {history_text}

    User's new question:
    {question}

    Rules:
    - Use ONLY these tables and columns. If the question asks about other tables, say "Not available".
    - Use [TableName] and [ColumnName] with square brackets.
    - Ensure the query runs in Microsoft SQL Server.
    - Do not invent columns.
    - If the question contains enough details (e.g., FacilityID, year), generate a valid SQL query.
    - If details are partially missing, generate SQL using safe defaults 
       (e.g., use the user's default facility, or most recent year available).
    - SQL must be valid for Microsoft SQL Server syntax (T-SQL).
    - Do not include explanations, comments, or natural language. Only output the SQL query.

    """

    model = genai.GenerativeModel("gemini-2.5-flash")
    response = model.generate_content(prompt, generation_config={"temperature": 0})

    sanitized_query = sanitize_sql_query(response.text)
    print("QUESTION:", question)
    print("SQL GENERATED:", sanitized_query)
    return sanitized_query


def generate_chart_metadata(df):
    """
    Returns chart metadata JSON if data is suitable for a chart.
    """
    if df.empty or len(df.columns) < 2:
        return None

    # Simple rule: first col = category, second col = numeric
    col1, col2 = df.columns[:2]
    if pd.api.types.is_numeric_dtype(df[col2]):
        return {
            "type": "bar",
            "x": df[col1].astype(str).tolist(),
            "y": df[col2].tolist(),
            "x_label": col1,
            "y_label": col2
        }

    return None

from sqlalchemy import create_engine

DB_ENGINE = None

def init_db(server, database):
    global DB_ENGINE
    conn_str = (
        f"mssql+pyodbc://{server}/{database}"
        f"?driver=ODBC+Driver+17+for+SQL+Server&trusted_connection=yes"
    )
    DB_ENGINE = create_engine(conn_str, pool_pre_ping=True)
    return DB_ENGINE
def read_sql_query(sql):
    """
    Executes SQL query using global engine and returns a pandas DataFrame.
    """
    global DB_ENGINE
    if DB_ENGINE is None:
        raise RuntimeError("DB engine not initialized. Call init_db() first.")
    try:
        return pd.read_sql(sql, DB_ENGINE)
    except Exception as e:
        print(f"Error executing SQL query: {e}")
        return pd.DataFrame()


def enrich_with_names(df, server, database):
    """
    Replace ID/Code/Key columns in df with human-readable names by looking up in DB.
    """
    if df.empty:
        return df

    conn_str = (
        f"DRIVER={{ODBC Driver 17 for SQL Server}};"
        f"SERVER={server};"
        f"DATABASE={database};"
        "Trusted_Connection=yes;"
    )
    conn = pyodbc.connect(conn_str)
    cursor = conn.cursor()

    new_df = df.copy()

    for col in df.columns:
        if re.search(r"(?:_ID$|Id$|Code$|Key$)", col, re.IGNORECASE):
            base = re.sub(r"(?:_ID$|Id$|Code$|Key$)", "", col, flags=re.IGNORECASE)
            candidates = [f"{base}Name", f"{base}Label", f"{base}Title", base]

            for table in ALLOWED_TABLES:
                cursor.execute(
                    "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME=?",
                    (table,),
                )
                cols = [row[0] for row in cursor.fetchall()]
                name_col = next((c for c in candidates if c in cols), None)

                if name_col and col in cols:
                    lookup_sql = f"SELECT [{col}], [{name_col}] FROM [{table}]"
                    lookup_df = pd.read_sql(lookup_sql, conn)
                    mapping = dict(zip(lookup_df[col], lookup_df[name_col]))
                    new_df[col] = new_df[col].map(mapping).fillna(new_df[col])
                    break

    return new_df


# -------------------------------
# Natural Language Answer
# -------------------------------
def dataframe_to_nl(question, df):
    """
    Summarizes dataframe into plain English using Gemini.
    """
    sample_data = df.head(10).to_dict(orient="records")
    prompt = f"""
    You are an assistant summarizing SQL results into plain English answers.
    User question: {question}
    Query returned data: {sample_data}

    Provide a clear natural language answer for the user.
    If numeric aggregations are present (sum, count, avg), mention them clearly.
    If it's a detailed table, just describe what it contains (e.g., "Here are the top 10 rows").
    """

    model = genai.GenerativeModel("gemini-2.5-flash")
    response = model.generate_content(prompt, generation_config={"temperature": 0})

    return response.text


# -------------------------------
# Suggested Questions
# -------------------------------
def generate_suggested_questions(table_info):
    """
    Generates 5 suggested natural language questions from schema info.
    """
    schema_info = "\n".join(
        [f"Table: [{table}], Columns: [{', '.join(columns)}]"
         for table, columns in table_info.items()]
    )

    prompt = f"""
    You are generating example questions that a facility user might ask.

    Context schema:
    {schema_info}

    Guidelines:
    - Questions should be from an end-user’s perspective about their own data.
    - Do NOT suggest admin-style questions.
    - Focus on viewing reports, checking totals, reviewing submissions, or comparisons.
    - Keep questions short, clear, and conversational.
    - Provide 5 diverse questions.

    Example style:
    - "Show my facility’s total emissions for 2023."
    - "Give me a report of monthly emissions for my site."
    - "Compare this year’s emissions with last year for my facility."
    - "Show my energy usage breakdown by sector."
    - "What is my AQP submission status for 2023?"
    """

    model = genai.GenerativeModel("gemini-2.5-flash")
    response = model.generate_content(prompt, generation_config={"temperature": 0})

    questions = [q.strip("-• ") for q in response.text.split("\n") if q.strip()]
    return questions[:5]

def get_clarification_message(question, sql_query, table_info):
    """
    When SQL execution fails or returns empty, generate a user-friendly clarification.
    No technical/SQL words should appear in the message.
    """
    schema_info = "\n".join(
        [f"Table: [{table}], Columns: [{', '.join(columns)}]"
         for table, columns in table_info.items()]
    )

    prompt = f"""
    You are a helpful assistant for MRV Reporting.
    The user asked: "{question}"
    The system tried a query but could not return results.

    Your task:
    - Analyze what might be missing (example: year, facility name, product type).
    - Explain it in very simple language the user can understand.
    - DO NOT use technical terms like "SQL", "database", "query", "schema".
    - Just politely say what more information you need from them.

    Available schema (for your reasoning only, do not mention to user):
    {schema_info}

    Example style:
    - "Could you please tell me which facility you want to see the report for?"
    - "I need to know the year you are interested in."
    - "Do you want this for all products, or a specific one?"
    """

    model = genai.GenerativeModel("gemini-2.5-flash")
    response = model.generate_content(prompt, generation_config={"temperature": 0})
    return response.text.strip()