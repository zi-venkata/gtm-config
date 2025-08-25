from typing import Dict, Any

import json
import logging
from datetime import datetime
from crawler.simple_crawler import SimpleCrawler
from utils.logger import get_logger

logger = get_logger(__name__)


async def run_llm_extraction(url):
    """Run LLM extraction example with business-specific analysis"""
    logger.info("=== LLM Extraction Example (Business-Specific Analysis) ===")

    # Check if OpenAI API key is available
    import os
    if not os.getenv('OPENAI_API_KEY'):
        logger.error("OPENAI_API_KEY not set. Please set it in your environment:")
        logger.error("export OPENAI_API_KEY='your-api-key'")
        logger.error("Or add it to your .env file")
        return None

    # Initialize Crawl4AI crawler with LLM extraction
    crawler = SimpleCrawler(config={
            'enable_stealth': True,
            'headless': True,
            'llm_provider':'openai'
        }
    )

    logger.info(f"Analyzing Company: {url}")
    logger.info("-" * 60)

    try:
        # Crawl with LLM extraction
        result = await crawler.crawl_url(
            url,
            use_llm_extraction=True
        )

        logger.debug(f"Crawl result: {result}")
        if 'success' in result and 'extracted_data' in result:
            analysis = {
                'url': result['url'],
                'title': result['title'],
                'extracted_data': result['extracted_data']
            }
            logger.info("Analyzing extracted data")
            # Generate comprehensive LLM analysis report and return JSON data
            llm_report = generate_llm_analysis_report(analysis)
            json_results = prepare_llm_analysis_for_database(analysis, llm_report)

            logger.info(f"Analysis complete for {url}")
            return json_results
        else:
            logger.error(f"Failed to extract data from {url}")
            if result.error_message:
                logger.error(f"Error: {result.error_message}")
            return None

    except Exception as e:
        logger.error(f"Failed to analyze {url}: {e}", exc_info=True)
        return None


def generate_llm_analysis_report(analysis):
    """Generate comprehensive LLM analysis report for a single company"""
    report = []

    company = analysis['extracted_data'].get('company_analysis', {})
    positioning = analysis['extracted_data'].get('positioning_insights', {})
    categories = analysis['extracted_data'].get('messaging_categories', [])

    report.append(f" COMPANY ANALYSIS: {analysis['title'] or analysis['url']}")
    report.append(f"   URL: {analysis['url']}")
    report.append(f"   Business: {company.get('business_type', 'N/A')} in {company.get('primary_industry', 'N/A')}")
    report.append(f"   Market Position: {positioning.get('market_position', 'N/A')}")
    report.append(f"   Brand Voice: {positioning.get('brand_voice', 'N/A')}")
    report.append(f"   Messaging Categories: {len(categories)}")
    report.append("")

    if categories:
        report.append(" MESSAGING CATEGORIES:")
        for j, category in enumerate(categories, 1):
            report.append(f"   {j}. {category.get('category_name', 'Unknown')}")
            report.append(f"      Target: {category.get('target_audience', 'N/A')}")
            report.append(f"      Value Props: {len(category.get('value_propositions', []))}")
            if category.get('value_propositions'):
                for prop in category.get('value_propositions', []):
                    report.append(f"        • {prop}")
        report.append("")

    return "\n".join(report)


def prepare_llm_analysis_for_database(analysis, report_text):
    """Prepare LLM analysis results for database storage as JSON"""

    # Extract data for single company
    company = analysis['extracted_data'].get('company_analysis', {})
    positioning = analysis['extracted_data'].get('positioning_insights', {})
    categories = analysis['extracted_data'].get('messaging_categories', [])

    primary_industry = company.get('primary_industry', 'Unknown')
    business_type = company.get('business_type', 'Unknown')
    total_messaging_categories = len(categories)

    # Convert to serializable format for database storage
    serializable_analysis = {
        "url": analysis['url'],
        "title": analysis['title'],
        "extracted_data": analysis['extracted_data']
    }

    # Prepare the complete JSON structure for database
    database_json = {
        "analysis_metadata": {
            "timestamp": datetime.now().isoformat(),
            "url": analysis['url'],
            "title": analysis['title'],
            "primary_industry": primary_industry,
            "business_type": business_type,
            "total_messaging_categories": total_messaging_categories,
            "market_position": positioning.get('market_position', 'N/A'),
            "brand_voice": positioning.get('brand_voice', 'N/A')
        },
        "summary_report": report_text,
        "detailed_analysis": serializable_analysis
    }

    return database_json


# Alternative: Return individual JSON fields for separate database columns
def extract_database_fields(json_results):
    """Extract individual JSON fields for separate database columns"""
    if not json_results:
        return None

    return {
        'url': json_results['analysis_metadata']['url'],
        'title': json_results['analysis_metadata']['title'],
        'primary_industry': json_results['analysis_metadata']['primary_industry'],
        'business_type': json_results['analysis_metadata']['business_type'],
        'market_position': json_results['analysis_metadata']['market_position'],
        'brand_voice': json_results['analysis_metadata']['brand_voice'],
        'total_messaging_categories': json_results['analysis_metadata']['total_messaging_categories'],
        'metadata_json': json.dumps(json_results['analysis_metadata']),
        'summary_report_text': json_results['summary_report'],
        'detailed_analysis_json': json.dumps(json_results['detailed_analysis']),
        'analysis_timestamp': json_results['analysis_metadata']['timestamp']
    }

