import logging
from typing import Dict, Any, List

from langchain_core.prompts import ChatPromptTemplate
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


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
                    "company_description": {"type": "string"},
                    "industry_context": {"type": "string"},
                    "target_markets": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
                    "core_offerings": {"type": "array", "items": {"type": "string"}, "maxItems": 5}
                }
            },
            "products_solutions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "product_name": {"type": "string"},
                        "product_category": {"type": "string"},
                        "product_description": {"type": "string"},
                        "target_customers": {"type": "string"},
                        "target_company_size": {"type": "string"},
                        "pain_points_addressed": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
                        "value_propositions": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
                        "proof_points": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
                        "key_features": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
                        "messaging_theme": {"type": "string"},
                        "positioning_statement": {"type": "string"}
                    }
                },
                "maxItems": 10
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


def get_default_instruction(db_session: Session, default_id: int = 1) -> ChatPromptTemplate:
    """Get the default extraction instruction for business analysis."""

    default_template = """Analyze this website content to extract customer-centric business insights and competitive intelligence, with a focus on messaging and positioning based on the products/solutions offered.

    URL: {url}
    Content: {content}

    Extract the following information in JSON format:

    1. Company Overview:
       - company_name: Company name
       - business_model: Primary business model (B2B, B2C, SaaS, etc.)
       - industry_sector: Main industry vertical
       - company_size: Estimated company size (if mentioned)
       - company_description: Comprehensive description of the company, its mission, vision, and what it does (max 500 chars)
       - industry_context: Broader industry context, trends, and market dynamics the company operates in (max 300 chars)

    2. Products/Solutions Analysis (array of objects for each major offering):
       - product_name: Name of the product/solution
       - product_category: Type of solution (software, service, platform, etc.)
       - product_description: Detailed description of what the product/solution does, its capabilities, and how it works (max 400 chars)
       - target_customers: Who this product is designed for (max 100 chars)
       - target_company_size: Ideal company size or scale of target customers (startup, SMB, enterprise, etc.) (max 100 chars)
       - pain_points_addressed: List of customer challenges/problems this solves (max 5)
       - value_propositions: Key benefits and value delivered (max 5)
       - proof_points: Evidence of success (case studies, testimonials, metrics, awards) (max 5)
       - key_features: Main capabilities and features (max 5)
       - messaging_theme: Specific messaging theme for this product (max 200 chars)
       - positioning_statement: How the product is positioned in the market (max 200 chars)

    3. Customer Pain Points & Challenges:
       - primary_pain_points: Main customer problems mentioned (max 5)
       - industry_challenges: Broader industry issues addressed (max 3)
       - customer_frustrations: Specific frustrations highlighted (max 3)

    4. Value Proposition Analysis:
       - primary_value_prop: Main value proposition
       - secondary_value_props: Additional value propositions (max 3)
       - competitive_advantages: What makes them different (max 3)
       - success_metrics: Quantifiable benefits mentioned (max 3)

    5. Proof Points & Social Proof:
       - customer_testimonials: Customer quotes or testimonials (max 3)
       - case_studies: Success stories mentioned (max 3)
       - metrics_results: Performance metrics or results (max 3)
       - awards_certifications: Recognition or certifications (max 3)

    6. Market Positioning:
       - target_market: Primary target market segments
       - competitive_position: How they position against competitors
       - unique_selling_points: What makes them unique (max 3)

    7. Messaging & Positioning Insights:
       - messaging_categories: Array of up to 5 categories, each with:
         - category_name: Specific messaging theme
         - key_messaging: Primary message (max 200 chars)
         - value_propositions: Value propositions (max 3)
         - target_audience: Target audience (max 100 chars)
       - overall_positioning: Summary of company positioning based on products (max 300 chars)
       - differentiators: Key differentiators tied to products (max 3)

    Focus on extracting specific customer pain points, clear value propositions, and concrete proof points per product. Incorporate messaging and positioning derived from customer-focused content, such as pain points, challenges, value props, and proof points for each offering. Look for actual customer quotes, case studies, metrics, and success stories. Base analysis on the company's actual messaging and product-specific content.

    For company_description, provide a comprehensive overview of what the company does, its mission, and its core business. For industry_context, describe the broader market landscape, trends, and challenges in the industry. For product_description, provide detailed information about what each product/solution does and how it works. For target_company_size, specify the ideal customer company size (e.g., "Startups", "SMB (10-500 employees)", "Enterprise (1000+ employees)", "Mid-market (500-1000 employees)").

    Return valid JSON only."""

    template = default_template

    if db_session:
        try:
            from src.dao.models import LLMTemplate
            db_template = db_session.query(LLMTemplate).filter(
                LLMTemplate.id == default_id
            ).first()
            if db_template and db_template.template:
                template = db_template.template
                logger.info(f"Using LLM template from database (ID: {default_id})")
            else:
                logger.warning(f"LLM template not found in database (ID: {default_id}), using fallback template")
        except Exception as e:
            logger.error(f"Error retrieving LLM template from database: {e}")

    return ChatPromptTemplate.from_template(template)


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
