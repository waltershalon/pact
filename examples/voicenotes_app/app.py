from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
from pact_impl.extract_voicenotes_impl import extract_voicenotes
import traceback

app = Flask(__name__)
CORS(app)

@app.route('/')
def index():
    """Render the main application page."""
    return render_template('index.html')

@app.route('/api/extract_voicenotes', methods=['POST'])
def api_extract_voicenotes():
    """
    Extract structured notes from a voice transcript.
    
    Expected JSON body:
    {
        "transcript": "Full conversation transcript..."
    }
    
    Returns:
    {
        "conversation_type": {
            "detected_type": "...",
            "speaker_count": "...",
            "formality": "..."
        },
        "tasks": [
            {
                "title": "...",
                "assignee": "...",
                "deadline": "...",
                "priority": "...",
                "source_quote": "..."
            }
        ],
        "insights": [
            {
                "summary": "...",
                "category": "...",
                "confidence": "...",
                "source_quote": "..."
            }
        ],
        "summary": "..."
    }
    """
    try:
        # Validate request has JSON body
        if not request.is_json:
            return jsonify({
                'error': 'Request must be JSON',
                'message': 'Content-Type must be application/json'
            }), 400
        
        data = request.json
        
        # Validate required fields
        if 'transcript' not in data:
            return jsonify({
                'error': 'Missing required field',
                'message': 'Field "transcript" is required'
            }), 400
        
        transcript = data['transcript']
        
        # Validate transcript is a non-empty string
        if not isinstance(transcript, str):
            return jsonify({
                'error': 'Invalid field type',
                'message': 'Field "transcript" must be a string'
            }), 400
        
        if not transcript.strip():
            return jsonify({
                'error': 'Invalid field value',
                'message': 'Field "transcript" cannot be empty'
            }), 400
        
        # Call the backend function
        result = extract_voicenotes(transcript=transcript)
        
        # Return the result
        return jsonify(result), 200
    
    except ValueError as e:
        # Handle validation errors from the backend
        return jsonify({
            'error': 'Validation error',
            'message': str(e)
        }), 400
    
    except Exception as e:
        # Handle unexpected errors
        app.logger.error(f"Error in extract_voicenotes: {str(e)}")
        app.logger.error(traceback.format_exc())
        return jsonify({
            'error': 'Internal server error',
            'message': 'An unexpected error occurred while processing your request',
            'details': str(e) if app.debug else None
        }), 500

@app.errorhandler(404)
def not_found(error):
    """Handle 404 errors."""
    return jsonify({
        'error': 'Not found',
        'message': 'The requested resource was not found'
    }), 404

@app.errorhandler(500)
def internal_error(error):
    """Handle 500 errors."""
    app.logger.error(f"Internal server error: {str(error)}")
    app.logger.error(traceback.format_exc())
    return jsonify({
        'error': 'Internal server error',
        'message': 'An unexpected error occurred on the server'
    }), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5005, debug=True)