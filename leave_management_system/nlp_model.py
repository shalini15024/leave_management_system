import logging
from transformers import pipeline

# Initialize logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

classifier = None  # Lazy loading
labels = ["Medical", "Personal", "Emergency"]

def _load_classifier():
    """Lazy load the classifier model on first use"""
    global classifier
    if classifier is None:
        logger.info("Loading zero-shot-classification model...")
        classifier = pipeline("zero-shot-classification")
        logger.info("Model loaded successfully")
    return classifier

def classify_leave_reason(text):
    """
    Classify leave request by reason into predefined categories.
    
    Args:
        text (str): Leave reason text to classify
        
    Returns:
        tuple: (category, confidence) where:
               - category (str): One of ["Medical", "Personal", "Emergency"]
               - confidence (float): Confidence score between 0 and 1
               Returns (None, None) if classification fails
        
    Raises:
        ValueError: If text is empty or not a string
    """
    try:
        # Input validation
        if not text or not isinstance(text, str):
            logger.warning(f"Invalid input: {text}")
            raise ValueError("Text must be a non-empty string")
        
        # Strip whitespace
        text = text.strip()
        if not text:
            logger.warning("Empty text after stripping whitespace")
            raise ValueError("Text cannot be empty")
        
        # Load classifier on first use
        clf = _load_classifier()
        
        # Classify
        logger.info(f"Classifying: {text[:50]}...")
        result = clf(text, labels)
        
        # Validate result
        if not result.get('labels') or not result.get('scores'):
            logger.error("Empty classification result")
            return None, None
        
        category = result['labels'][0]
        confidence = result['scores'][0]
        
        logger.info(f"Classification result: {category} (confidence: {confidence:.2f})")
        return category, confidence
        
    except ValueError as e:
        logger.error(f"Validation error: {str(e)}")
        return None, None
    except Exception as e:
        logger.error(f"Classification error: {str(e)}")
        return None, None   