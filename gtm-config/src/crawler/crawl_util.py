from typing import Dict, Any, List


def get_default_schema() -> Dict[str, Any]:
    """Get the default extraction schema for business analysis."""
    return {
        "type": "object",
        "properties": {
            "company_analysis": {
                "type": "object",
                "properties": {
                    "business_type": {"type": "string"},
                    "primary_industry": {"type": "string"},
                    "target_markets": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
                    "core_offerings": {"type": "array", "items": {"type": "string"}, "maxItems": 5}
                }
            },
            "messaging_categories": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "category_name": {"type": "string"},
                        "key_messaging": {"type": "string"},
                        "value_propositions": {"type": "array", "items": {"type": "string"}, "maxItems": 3},
                        "target_audience": {"type": "string"}
                    }
                },
                "maxItems": 5
            },
            "positioning_insights": {
                "type": "object",
                "properties": {
                    "market_position": {"type": "string"},
                    "key_differentiators": {"type": "array", "items": {"type": "string"}, "maxItems": 3},
                    "brand_voice": {"type": "string"}
                }
            }
        }
    }


def get_default_instruction() -> str:
    """Get the default extraction instruction for business analysis."""
    return """
    Analyze this company's website content to extract business insights.

    STEPS:
    1. Identify business type, industry, target markets, and core offerings
    2. Extract actual messaging themes used by the company
    3. Determine positioning strategy and competitive advantages

    GUIDELINES:
    - Focus on THEIR specific business, not generic categories
    - Look for actual product names, service offerings, and value propositions
    - Identify real target customers and use cases
    - Extract actual competitive advantages and differentiators
    - Analyze their brand voice and messaging tone
    """

def js_code() -> List[str]:
    js_list = [
        "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});",
        "Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});",
        "Object.defineProperty(navigator, 'languages', {get: () => ['en-US', 'en']});",
        "Object.defineProperty(navigator, 'platform', {get: () => 'MacIntel'});",
        "Object.defineProperty(navigator, 'hardwareConcurrency', {get: () => 8});",
        "Object.defineProperty(navigator, 'deviceMemory', {get: () => 8});",
        "Object.defineProperty(navigator, 'maxTouchPoints', {get: () => 0});",
        "Object.defineProperty(navigator, 'cookieEnabled', {get: () => true});",
    ]
    try:
        with open('js_code.js', 'r', encoding='utf-8') as file:
            js_content = file.read()
            js_list.extend([js_content])
    except IOError:
        pass

    return js_list
