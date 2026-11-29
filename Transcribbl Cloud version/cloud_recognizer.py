import os
import json
from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from PySide6.QtCore import QSettings

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None


def configured_api_key():
    settings = QSettings("Transcribbl", "Transcribbl")
    api_key = settings.value("api_key", "").strip()
    if api_key:
        return api_key

    if load_dotenv is not None and not os.getenv("GEMINI_API_KEY"):
        load_dotenv()
    return os.getenv("GEMINI_API_KEY", "").strip()


class SkippedFloor(BaseModel):
    floor: str = Field(description="Skipped floor number(s) or identifier(s).")
    reason: str = Field(description="Reason for skipping those floors, such as vacant or unoccupied.")

class SkippedFloor(BaseModel):
    floor: str = Field(description="The floor number(s) or identifier(s) that were skipped (e.g., '10, 24'). Blank string if empty.")
    reason: str = Field(description="The reason the floor(s) were skipped (e.g., 'vacant', 'unoccupied'). Blank string if empty.")

class TableRow(BaseModel):
    floor: str = Field(description="Floor number or identifier. Blank string if empty.")
    space: str = Field(description="Tenant or space name. Blank string if empty.")
    light_fc: str = Field(description="Light reading in fc. Blank string if empty.")
    temp_f: str = Field(description="Temperature reading in deg F. Blank string if empty.")
    rh_pct: str = Field(description="Relative humidity reading in %. Blank string if empty.")
    time: str = Field(description="Time of reading. Blank string if empty.")
    co2_ppm: str = Field(description="CO2 reading in ppm. Blank string if empty.")
    voc_ug_m3: str = Field(description="VOC reading. Blank string if empty.")
    comments: str = Field(description="Row comments. Blank string if empty.")

class FormExtraction(BaseModel):
    building_name: str = Field(description="Building Name header. Blank string if empty.")
    completed_by: str = Field(description="Completed By header. Blank string if empty.")
    date: str = Field(description="Date header. Blank string if empty.")
    building_escort: str = Field(description="Building Escort header. Blank string if empty.")
    co2_meter_number: str = Field(description="CO2 Meter Number header. Blank string if empty.")
<<<<<<< HEAD
    skipped_floors: list[SkippedFloor] = Field(description="Skipped floors and reasons from handwritten margin notes. Empty list if none.")
    misc_notes: str = Field(description="Other handwritten margin observations. Blank string if none.")
=======
    skipped_floors: list[SkippedFloor] = Field(description="Extract skipped floors and their reasons from handwritten margin notes at the very top of the page.")
    misc_notes: str = Field(description="Any other general handwritten notes at the top that do not belong to a specific table row or skipped floor.")
>>>>>>> 82c2ebf6e9dd4e76385db7b362a33075a245b89e
    table_data: list[TableRow] = Field(description="List of table rows.")

class CloudFormRecognizer:
    def __init__(self, api_key: str = None):
        if not api_key:
            api_key = configured_api_key()

        if not api_key:
            raise ValueError("API Key not configured. Please enter it in the Settings menu.")

        self.client = genai.Client(api_key=api_key)
        self.model_name = "gemini-3.6-flash"
        print(f"Using Cloud Vision model: {self.model_name}")

    def process_document(self, img):
        prompt = (
            "You are an expert environmental document parser. Analyze this site visit form. "
            "1. Extract header fields (Building Name, Completed By, Date, Building Escort, CO2 Meter #).\n"
            "2. Extract each table row with exact cell values across the columns.\n"
<<<<<<< HEAD
            "3. Read the handwritten notes at the top and in the margins. "
            "Put skipped floors and their reasons (e.g. '10, 24 - unoccupied') in skipped_floors. "
            "Put other observations (e.g. 'Confirmed TVOC meter went to zero outside' or "
            "'10, 11, 12 - NRC to keep; give up other floors') in misc_notes.\n"
=======
            "3. Look for handwritten margin notes at the very top of the page. Extract any notes about skipped floors (e.g. '10, 24 - unoccupied') into 'skipped_floors'. Put all other general top notes into 'misc_notes'.\n"
>>>>>>> 82c2ebf6e9dd4e76385db7b362a33075a245b89e
            "Return exact handwritten values faithfully."
        )

        response = self.client.models.generate_content(
            model=self.model_name,
            contents=[prompt, img],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=FormExtraction,
                temperature=0.1,
            ),
        )

        return json.loads(response.text)
