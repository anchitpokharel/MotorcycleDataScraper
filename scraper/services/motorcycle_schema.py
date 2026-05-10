from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any


@dataclass(frozen=True)
class ExcelColumn:
    key: str
    label: str
    group: str = ""
    note: str = ""


EXCEL_COLUMNS = [
    ExcelColumn("row_number", "", "", "NOTES"),
    ExcelColumn("manufacturer", "Manufacturer", "General Information"),
    ExcelColumn("manufacturer_url", "Manufacturer's USA URL"),
    ExcelColumn("year", "Year"),
    ExcelColumn("model", "Model"),
    ExcelColumn("model_url", "Model Specific URL"),
    ExcelColumn("picture_url", "Picture URL\nor\nPicture Name"),
    ExcelColumn("base_msrp_usd", "Base MSRP\n(US $)"),
    ExcelColumn("style", "Style"),
    ExcelColumn("engine_type", "Type", "Engine"),
    ExcelColumn("engine_layout", "Layout"),
    ExcelColumn("engine_size_cc", "Size (cc)", "", "(or N/A)"),
    ExcelColumn("horsepower_bhp", "Horsepower\n(bhp)"),
    ExcelColumn("torque_ft_lbs", "Torque\n(ft lbs)"),
    ExcelColumn("redline_rpm", "Redline (RPM)"),
    ExcelColumn("fueling", "Fueling"),
    ExcelColumn("supercharger", "Supercharger"),
    ExcelColumn("turbocharger", "Turbocharger"),
    ExcelColumn("cooling", "Cooling"),
    ExcelColumn("stroke", "Stroke", "", "(or N/A)"),
    ExcelColumn("kick_starter", "Kick Starter"),
    ExcelColumn("electric_starter", "Electric Starter"),
    ExcelColumn("final_drive", "Final Drive", "Transmission"),
    ExcelColumn("automatic_transmission", "Automatic Transmission"),
    ExcelColumn("awd", "AWD"),
    ExcelColumn("quick_shifter", "Quick Shifter"),
    ExcelColumn("slipper_clutch", "Slipper Clutch"),
    ExcelColumn("reverse_gear", "Reverse Gear"),
    ExcelColumn("hill_hold", "Hill Hold"),
    ExcelColumn("number_of_gears", "Number of Gears"),
    ExcelColumn("abs", "ABS", "Electronic Rider Aids"),
    ExcelColumn("ride_by_wire", "Ride-by-Wire"),
    ExcelColumn("traction_control", "Traction Control"),
    ExcelColumn("electronic_suspension", "Electronic Suspension"),
    ExcelColumn("active_semi_active_suspension", "Active/Semi-Active Suspension"),
    ExcelColumn("integrated_gps", "Integrated GPS", "Electronics"),
    ExcelColumn("integrated_stereo", "Integrated Stereo"),
    ExcelColumn("satellite_radio", "Satellite Radio"),
    ExcelColumn("tire_pressure_monitor", "Tire Pressure Monitor", "", "(TPMS)"),
    ExcelColumn("cruise_control", "Cruise Control", "Convenience/Comfort"),
    ExcelColumn("adaptive_cruise_control", "Adaptive Cruise Control"),
    ExcelColumn("heated_grips", "Heated Grips"),
    ExcelColumn("heated_seat", "Heated Seat"),
    ExcelColumn("keyless_ignition", "Keyless Ignition"),
    ExcelColumn("center_stand", "Center Stand"),
    ExcelColumn("integrated_side_bags", "Integrated Side Bags"),
    ExcelColumn("top_case", "Top Case"),
    ExcelColumn("central_locking", "Central Locking"),
    ExcelColumn("manual_windshield", "Manual Windshield"),
    ExcelColumn("electric_windshield", "Electric Windshield"),
    ExcelColumn("gear_indicator", "Gear Indicator"),
    ExcelColumn("mpg_max", "MPG (Max)", "Dimensions & Capacities", '(Combined) Put "N/A" for electric bikes.'),
    ExcelColumn("mpge_max", "MPGe (Max)", "", '(Combined)\nPut "N/A" for non-electric bikes.'),
    ExcelColumn("max_range_miles", "Max Range (miles)"),
    ExcelColumn("dry_weight_lbs", "Dry Weight (lbs)"),
    ExcelColumn("wet_weight_lbs", "Wet Weight (lbs)"),
    ExcelColumn("fuel_capacity_gal", "Fuel Capacity (gal)", "", 'Including Reserve\nPut "N/A" for electric bikes.'),
    ExcelColumn(
        "battery_capacity_kwh",
        "Battery Capacity (kWh)",
        "",
        "Use the nominal value if available. Put \"N/A\" for non-electric bikes.\nWatts = Amps x Volts",
    ),
    ExcelColumn("lowest_seat_height_in", "Lowest Seat Height (in)"),
    ExcelColumn("highest_seat_height_in", "Highest Seat Height (in)"),
    ExcelColumn("rake_degrees", "Rake (Degrees)"),
    ExcelColumn("trail_inches", "Trail (inches)"),
    ExcelColumn("wheelbase_inches", "Wheelbase (inches)"),
    ExcelColumn(
        "front_tire_size",
        "Front Tire Size",
        "",
        "W/AR-R where:\nW = Width (mm)\nAR = Aspect Ratio (%)\nR = Rim Size (in)\nExample: 130/70-18",
    ),
    ExcelColumn(
        "rear_tire_size",
        "Rear Tire Size",
        "",
        "W/AR-R where:\n W = Width (mm)\nAR = Aspect Ratio (%)\nR = Rim Size (in)\nExample: 200/55-16",
    ),
    ExcelColumn("zero_to_sixty_mph_sec", "0-60 mph (sec)", "Performance"),
    ExcelColumn("quarter_mile_sec", "1/4 Mile (sec)"),
    ExcelColumn("quarter_mile_trap_speed_mph", "1/4 Mile Trap Speed (mph)"),
    ExcelColumn("max_speed_mph", "Max Speed (mph)"),
]

WORKBOOK_FIELD_KEYS = [column.key for column in EXCEL_COLUMNS]

BASIC_COLUMNS = ["brand", "model", "engine", "price", "source"]

IDENTITY_FIELD_KEYS = ["manufacturer", "year", "model", "model_url"]

IMPORTANT_FIELD_KEYS = [
    "manufacturer",
    "year",
    "model",
    "model_url",
    "base_msrp_usd",
    "style",
    "engine_type",
    "engine_layout",
    "engine_size_cc",
    "horsepower_bhp",
    "torque_ft_lbs",
    "fueling",
    "cooling",
    "final_drive",
    "number_of_gears",
    "abs",
    "traction_control",
    "wet_weight_lbs",
    "fuel_capacity_gal",
    "lowest_seat_height_in",
    "front_tire_size",
    "rear_tire_size",
]

EXTRACTION_SECTIONS = {
    "general_information": [
        "manufacturer",
        "manufacturer_url",
        "year",
        "model",
        "model_url",
        "picture_url",
        "base_msrp_usd",
        "style",
        "engine_type",
    ],
    "engine": [
        "manufacturer",
        "year",
        "model",
        "model_url",
        "engine_type",
        "engine_layout",
        "engine_size_cc",
        "horsepower_bhp",
        "torque_ft_lbs",
        "redline_rpm",
        "fueling",
        "supercharger",
        "turbocharger",
        "cooling",
        "stroke",
        "kick_starter",
        "electric_starter",
    ],
    "transmission_and_rider_aids": [
        "manufacturer",
        "year",
        "model",
        "model_url",
        "final_drive",
        "automatic_transmission",
        "awd",
        "quick_shifter",
        "slipper_clutch",
        "reverse_gear",
        "hill_hold",
        "number_of_gears",
        "abs",
        "ride_by_wire",
        "traction_control",
        "electronic_suspension",
        "active_semi_active_suspension",
    ],
    "electronics_and_comfort": [
        "manufacturer",
        "year",
        "model",
        "model_url",
        "integrated_gps",
        "integrated_stereo",
        "satellite_radio",
        "tire_pressure_monitor",
        "cruise_control",
        "adaptive_cruise_control",
        "heated_grips",
        "heated_seat",
        "keyless_ignition",
        "center_stand",
        "integrated_side_bags",
        "top_case",
        "central_locking",
        "manual_windshield",
        "electric_windshield",
        "gear_indicator",
    ],
    "dimensions_and_capacities": [
        "manufacturer",
        "year",
        "model",
        "model_url",
        "mpg_max",
        "mpge_max",
        "max_range_miles",
        "dry_weight_lbs",
        "wet_weight_lbs",
        "fuel_capacity_gal",
        "battery_capacity_kwh",
        "lowest_seat_height_in",
        "highest_seat_height_in",
        "rake_degrees",
        "trail_inches",
        "wheelbase_inches",
        "front_tire_size",
        "rear_tire_size",
    ],
    "performance": [
        "manufacturer",
        "year",
        "model",
        "model_url",
        "zero_to_sixty_mph_sec",
        "quarter_mile_sec",
        "quarter_mile_trap_speed_mph",
        "max_speed_mph",
    ],
}

PICK_LISTS = {
    "Year": ["---", "2021", "2022", "2023", "2024", "2025", "2026", "2027", "2028", "2029", "2030"],
    "Manufacturers": [
        "---",
        "AJP",
        "Alien Rides",
        "Aprilia_POPULAR",
        "Arch",
        "Benelli",
        "Beta",
        "BMW_POPULAR",
        "Boss Hoss",
        "Buell",
        "Cake",
        "Caofen",
        "CFMOTO",
        "Christini",
        "Ducati_POPULAR",
        "GasGas",
        "Harley-Davidson_POPULAR",
        "Honda_POPULAR",
        "Husqvarna",
        "Indian_POPULAR",
        "Kawasaki_POPULAR",
        "KTM_POPULAR",
        "Moto Guzzi",
        "MV Agusta",
        "Royal Enfield",
        "Sherco",
        "Suzuki_POPULAR",
        "Triumph_POPULAR",
        "Yamaha_POPULAR",
        "Zero",
    ],
    "Style": [
        "---",
        "Adventure",
        "Bagger",
        "Balance Bike",
        "Bobber",
        "Cafe Racer",
        "Classic",
        "Crossover",
        "Cruiser",
        "Dual Sport",
        "Enduro",
        "Mini Moto",
        "Naked",
        "Off-Road/Motocross",
        "Pit Bike",
        "Racetrack",
        "Retro",
        "Scooter",
        "Scrambler",
        "Sport/Supersport",
        "Standard",
        "Supermoto",
        "Touring",
        "Trials",
        "Utility",
    ],
    "Engine Layout": [
        "---",
        "Single",
        "Flat Twin",
        "Parallel Twin",
        "L-Twin",
        "V-Twin",
        "V4",
        "V6",
        "V8",
        "Inline-2",
        "Inline-3",
        "Inline-4",
        "Inline-6",
        "Flat-Six",
    ],
    "Final Drive": ["---", "Belt", "Chain", "Hub Motor", "Shaft"],
    "Engine Type": ["---", "Internal Combustion", "Electric", "Hybrid", "Turbine"],
    "Cooling": ["---", "Liquid", "Air", "Liquid + Air", "Liquid + Oil", "Oil", "Air + Oil"],
    "Stroke": ["---", "0 (Electric)", "2", "4", "N/A"],
    "Fueling": ["---", "EFI", "Carb", "Batteries"],
    "YesNo": ["---", "No", "Standard", "Optional"],
    "Gears": ["---", "1", "2", "3", "4", "5", "6", "7"],
}

VALIDATION_BY_KEY = {
    "manufacturer": "Manufacturers",
    "year": "Year",
    "style": "Style",
    "engine_type": "Engine Type",
    "engine_layout": "Engine Layout",
    "fueling": "Fueling",
    "cooling": "Cooling",
    "stroke": "Stroke",
    "final_drive": "Final Drive",
    "number_of_gears": "Gears",
}

YES_NO_KEYS = {
    "supercharger",
    "turbocharger",
    "kick_starter",
    "electric_starter",
    "automatic_transmission",
    "awd",
    "quick_shifter",
    "slipper_clutch",
    "reverse_gear",
    "hill_hold",
    "abs",
    "ride_by_wire",
    "traction_control",
    "electronic_suspension",
    "active_semi_active_suspension",
    "integrated_gps",
    "integrated_stereo",
    "satellite_radio",
    "tire_pressure_monitor",
    "cruise_control",
    "adaptive_cruise_control",
    "heated_grips",
    "heated_seat",
    "keyless_ignition",
    "center_stand",
    "integrated_side_bags",
    "top_case",
    "central_locking",
    "manual_windshield",
    "electric_windshield",
    "gear_indicator",
}

for key in YES_NO_KEYS:
    VALIDATION_BY_KEY[key] = "YesNo"

FIELD_ALIASES = {
    "manufacturer": ["manufacturer", "brand", "make", "maker"],
    "manufacturer_url": ["manufacturer_url", "manufacturer_usa_url", "brand_url", "make_url", "usa_url"],
    "year": ["year", "model_year"],
    "model": ["model", "bike_model", "name", "model_name"],
    "model_url": ["model_url", "model_specific_url", "product_url", "source", "url", "source_url"],
    "picture_url": ["picture_url", "image_url", "photo_url", "picture_name"],
    "base_msrp_usd": ["base_msrp_usd", "base_msrp", "msrp", "price", "cost"],
    "style": ["style", "category", "class", "segment"],
    "engine_type": ["engine_type", "type", "powertrain"],
    "engine_layout": ["engine_layout", "layout", "configuration"],
    "engine_size_cc": ["engine_size_cc", "size_cc", "engine", "engine_size", "engine_capacity", "displacement"],
    "horsepower_bhp": ["horsepower_bhp", "horsepower", "power_bhp", "bhp", "hp"],
    "torque_ft_lbs": ["torque_ft_lbs", "torque", "torque_lb_ft", "torque_ftlb"],
    "redline_rpm": ["redline_rpm", "redline", "rpm"],
    "fueling": ["fueling", "fuel_system", "induction"],
    "battery_capacity_kwh": ["battery_capacity_kwh", "battery_capacity", "battery_kwh"],
    "mpg_max": ["mpg_max", "mpg", "fuel_economy_mpg"],
    "mpge_max": ["mpge_max", "mpge"],
    "max_range_miles": ["max_range_miles", "range_miles", "range"],
    "dry_weight_lbs": ["dry_weight_lbs", "dry_weight"],
    "wet_weight_lbs": ["wet_weight_lbs", "curb_weight_lbs", "wet_weight", "curb_weight"],
    "fuel_capacity_gal": ["fuel_capacity_gal", "fuel_capacity"],
    "lowest_seat_height_in": ["lowest_seat_height_in", "seat_height_in", "seat_height"],
    "highest_seat_height_in": ["highest_seat_height_in", "max_seat_height_in"],
    "rake_degrees": ["rake_degrees", "rake"],
    "trail_inches": ["trail_inches", "trail"],
    "wheelbase_inches": ["wheelbase_inches", "wheelbase"],
    "front_tire_size": ["front_tire_size", "front_tire"],
    "rear_tire_size": ["rear_tire_size", "rear_tire"],
    "zero_to_sixty_mph_sec": ["zero_to_sixty_mph_sec", "zero_to_sixty", "0_60_mph_sec"],
    "quarter_mile_sec": ["quarter_mile_sec", "quarter_mile"],
    "quarter_mile_trap_speed_mph": ["quarter_mile_trap_speed_mph", "quarter_mile_trap_speed"],
    "max_speed_mph": ["max_speed_mph", "top_speed_mph", "max_speed", "top_speed"],
}

for column in EXCEL_COLUMNS:
    FIELD_ALIASES.setdefault(column.key, [column.key])


def clean_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple, set)):
        return ", ".join(clean_value(item) for item in value if clean_value(item))
    return str(value).strip()


def normalize_motorcycle_record(item: dict[str, Any], fallback_source: str = "") -> dict[str, str]:
    record = {key: "" for key in WORKBOOK_FIELD_KEYS}

    for key in WORKBOOK_FIELD_KEYS:
        if key == "row_number":
            continue
        value = _first_alias_value(item, FIELD_ALIASES.get(key, [key]))
        record[key] = _clean_special_value(key, value)

    if not record["model_url"]:
        record["model_url"] = fallback_source
    if not record["manufacturer_url"] and record["manufacturer"]:
        from .catalog import manufacturer_url_for_name

        record["manufacturer_url"] = manufacturer_url_for_name(record["manufacturer"])

    _add_legacy_aliases(record, item, fallback_source)
    return record


def field_prompt() -> str:
    return field_prompt_for_keys(WORKBOOK_FIELD_KEYS)


def field_prompt_for_keys(keys: list[str]) -> str:
    parts = []
    for column in EXCEL_COLUMNS:
        if column.key == "row_number" or column.key not in keys:
            continue
        label = column.label.replace("\n", " ")
        parts.append(f"- {column.key}: {label}")
    return "\n".join(parts)


def workbook_row(record: dict[str, Any]) -> dict[str, str]:
    return {key: clean_value(record.get(key, "")) for key in WORKBOOK_FIELD_KEYS}


def _first_alias_value(item: dict[str, Any], aliases: list[str]) -> Any:
    for alias in aliases:
        if alias in item and item[alias] not in (None, ""):
            return item[alias]
    return ""


def _clean_special_value(key: str, value: Any) -> str:
    cleaned = clean_value(value)
    if not cleaned:
        return ""

    if key == "base_msrp_usd":
        return _money_to_plain_number(cleaned)
    if key in {
        "engine_size_cc",
        "horsepower_bhp",
        "torque_ft_lbs",
        "redline_rpm",
        "mpg_max",
        "mpge_max",
        "max_range_miles",
        "dry_weight_lbs",
        "wet_weight_lbs",
        "fuel_capacity_gal",
        "battery_capacity_kwh",
        "lowest_seat_height_in",
        "highest_seat_height_in",
        "rake_degrees",
        "trail_inches",
        "wheelbase_inches",
        "zero_to_sixty_mph_sec",
        "quarter_mile_sec",
        "quarter_mile_trap_speed_mph",
        "max_speed_mph",
    }:
        return _numeric_text(cleaned)
    if key in YES_NO_KEYS:
        return _yes_no_text(cleaned)
    return cleaned


def _money_to_plain_number(value: str) -> str:
    if value.upper() in {"N/A", "---"}:
        return value.upper()
    match = re.search(r"(\d[\d,]*(?:\.\d+)?)", value)
    if not match:
        return value
    return match.group(1).replace(",", "")


def _numeric_text(value: str) -> str:
    if value.upper() in {"N/A", "---"}:
        return value.upper()
    match = re.search(r"-?\d+(?:,\d{3})*(?:\.\d+)?", value)
    if not match:
        return value
    return match.group(0).replace(",", "")


def _yes_no_text(value: str) -> str:
    lower = value.strip().lower()
    if lower in {"yes", "included", "standard", "std"}:
        return "Standard"
    if lower in {"optional", "option"}:
        return "Optional"
    if lower in {"no", "none", "not available", "n/a", "false"}:
        return "No"
    return value


def _add_legacy_aliases(record: dict[str, str], item: dict[str, Any], fallback_source: str) -> None:
    record["brand"] = record.get("manufacturer", "")
    record["engine"] = record.get("engine_size_cc", "") or clean_value(item.get("engine", ""))
    record["price"] = record.get("base_msrp_usd", "")
    record["source"] = record.get("model_url", "") or fallback_source
