"""
Domain utilities for robust domain handling, normalization, and fallback logic.
"""

import re
import socket
import logging
from typing import List, Tuple, Optional
from urllib.parse import urlparse, urljoin

logger = logging.getLogger(__name__)


def normalize_domain(domain: str) -> str:
    """
    Normalize domain to include www prefix and proper format.
    
    Args:
        domain: Raw domain string
        
    Returns:
        Normalized domain with www prefix
    """
    if not domain:
        return domain
    
    # Convert to lowercase and strip whitespace
    domain = domain.lower().strip()
    
    # Remove protocol if present
    domain = domain.replace('http://', '').replace('https://', '')
    
    # Remove trailing slash
    domain = domain.rstrip('/')
    
    # Add www if not present
    if not domain.startswith('www.'):
        domain = f"www.{domain}"
    
    return domain


def get_alternative_domain(domain: str) -> str:
    """
    Get alternative domain format (with/without www).
    
    Args:
        domain: Original domain
        
    Returns:
        Alternative domain format
    """
    domain = domain.lower().strip()
    
    # Remove protocol if present
    domain = domain.replace('http://', '').replace('https://', '')
    domain = domain.rstrip('/')
    
    # If has www, return without www
    if domain.startswith('www.'):
        return domain[4:]  # Remove www.
    else:
        # If no www, return with www
        return f"www.{domain}"


def validate_domain_format(domain: str) -> bool:
    """
    Validate domain format using regex.
    
    Args:
        domain: Domain to validate
        
    Returns:
        True if valid format, False otherwise
    """
    if not domain:
        return False
    
    # Remove protocol and www for validation
    clean_domain = domain.lower().strip()
    clean_domain = clean_domain.replace('http://', '').replace('https://', '')
    clean_domain = clean_domain.replace('www.', '')
    
    # Domain regex pattern
    pattern = r'^(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}$'
    return bool(re.match(pattern, clean_domain))


def check_domain_resolution(domain: str, timeout: int = 5) -> bool:
    """
    Check if domain resolves via DNS.
    
    Args:
        domain: Domain to check
        timeout: DNS resolution timeout in seconds
        
    Returns:
        True if domain resolves, False otherwise
    """
    try:
        # Remove protocol and www for DNS check
        clean_domain = domain.lower().strip()
        clean_domain = clean_domain.replace('http://', '').replace('https://', '')
        clean_domain = clean_domain.replace('www.', '')
        
        socket.setdefaulttimeout(timeout)
        socket.gethostbyname(clean_domain)
        return True
    except (socket.gaierror, socket.timeout, OSError) as e:
        logger.warning(f"DNS resolution failed for {domain}: {e}")
        return False


def construct_proper_url(domain: str, protocol: str = 'https') -> str:
    """
    Construct proper URL for crawling.
    
    Args:
        domain: Domain string
        protocol: Protocol to use (http or https)
        
    Returns:
        Properly formatted URL
    """
    domain = normalize_domain(domain)
    return f"{protocol}://{domain}"


def get_domain_variants(domain: str) -> List[str]:
    """
    Get all possible domain variants for fallback.
    
    Args:
        domain: Original domain
        
    Returns:
        List of domain variants to try
    """
    variants = []
    
    # Clean domain
    clean_domain = domain.lower().strip()
    clean_domain = clean_domain.replace('http://', '').replace('https://', '')
    clean_domain = clean_domain.rstrip('/')
    
    # Variant 1: With www
    www_domain = f"www.{clean_domain.replace('www.', '')}"
    variants.append(www_domain)
    
    # Variant 2: Without www
    non_www_domain = clean_domain.replace('www.', '')
    if non_www_domain != www_domain:
        variants.append(non_www_domain)
    
    # Variant 3: With https
    variants.append(f"https://{www_domain}")
    
    # Variant 4: With http (fallback)
    variants.append(f"http://{www_domain}")
    
    return list(set(variants))  # Remove duplicates


def robust_domain_processing(domain: str) -> Tuple[str, List[str]]:
    """
    Process domain with robust error handling and fallback options.
    
    Args:
        domain: Original domain string
        
    Returns:
        Tuple of (primary_domain, fallback_domains)
    """
    logger.info(f"Processing domain: {domain}")
    
    # Validate domain format
    if not validate_domain_format(domain):
        logger.warning(f"Invalid domain format: {domain}")
        # Try to fix common issues
        domain = domain.replace(' ', '').replace('_', '.')
        if not validate_domain_format(domain):
            logger.error(f"Could not fix domain format: {domain}")
            return domain, []
    
    # Get all variants
    variants = get_domain_variants(domain)
    
    # Check DNS resolution for each variant
    working_variants = []
    for variant in variants:
        if check_domain_resolution(variant):
            working_variants.append(variant)
            logger.info(f"Domain resolves: {variant}")
        else:
            logger.warning(f"Domain does not resolve: {variant}")
    
    # Select primary domain (prefer www with https)
    primary_domain = None
    for variant in working_variants:
        if variant.startswith('https://www.'):
            primary_domain = variant
            break
    
    if not primary_domain:
        for variant in working_variants:
            if variant.startswith('https://'):
                primary_domain = variant
                break
    
    if not primary_domain:
        for variant in working_variants:
            if variant.startswith('www.'):
                primary_domain = f"https://{variant}"
                break
    
    if not primary_domain and working_variants:
        primary_domain = f"https://{working_variants[0]}"
    
    if not primary_domain:
        # Fallback to normalized domain even if DNS check fails
        normalized = normalize_domain(domain)
        primary_domain = f"https://{normalized}"
        logger.warning(f"Using fallback domain: {primary_domain}")
    
    # Remove primary from fallbacks
    fallback_domains = [v for v in working_variants if v != primary_domain]
    
    logger.info(f"Primary domain: {primary_domain}")
    logger.info(f"Fallback domains: {fallback_domains}")
    
    return primary_domain, fallback_domains


def extract_domain_from_url(url: str) -> str:
    """
    Extract domain from URL.
    
    Args:
        url: Full URL
        
    Returns:
        Extracted domain
    """
    try:
        parsed = urlparse(url)
        return parsed.netloc
    except Exception as e:
        logger.error(f"Failed to parse URL {url}: {e}")
        return url


def is_same_domain(url1: str, url2: str) -> bool:
    """
    Check if two URLs belong to the same domain.
    
    Args:
        url1: First URL
        url2: Second URL
        
    Returns:
        True if same domain, False otherwise
    """
    try:
        domain1 = extract_domain_from_url(url1)
        domain2 = extract_domain_from_url(url2)
        
        # Remove www for comparison
        domain1 = domain1.replace('www.', '')
        domain2 = domain2.replace('www.', '')
        
        return domain1 == domain2
    except Exception:
        return False


def sanitize_domain_for_logging(domain: str) -> str:
    """
    Sanitize domain for safe logging (remove sensitive parts).
    
    Args:
        domain: Domain to sanitize
        
    Returns:
        Sanitized domain
    """
    if not domain:
        return domain
    
    # Remove protocol
    domain = domain.replace('http://', '').replace('https://', '')
    
    # Keep only domain part (remove path, query, etc.)
    domain = domain.split('/')[0]
    
    return domain
