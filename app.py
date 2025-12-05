from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
import sys
import os

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from direct_rag import query_direct_rag, check_collections

app = Flask(__name__)
CORS(app)


@app.route('/')
def index():
    """Serve the main chat interface"""
    return render_template('index.html')


@app.route('/api/query', methods=['POST'])
def query():
    """Handle RAG queries"""
    try:
        data = request.get_json()
        user_query = data.get('query', '')
        k = data.get('k', 5)
        
        if not user_query:
            return jsonify({'error': 'No query provided'}), 400
        
        # Call the RAG function
        answer, notes_results, kg_results = query_direct_rag(
            query=user_query,
            k=k,
            use_gemini=True
        )
        
        # Format sources for frontend
        sources = []
        for hit in notes_results:
            sources.append({
                'disease': hit.payload.get('disease_category', 'Unknown'),
                'pdd': hit.payload.get('pdd', 'Unknown'),
                'score': round(hit.score, 4),
                'chain': hit.payload.get('diagnostic_chain', [])
            })
        
        return jsonify({
            'answer': answer,
            'sources': sources,
            'query': user_query
        })
        
    except Exception as e:
        print(f"Error in query endpoint: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/status', methods=['GET'])
def status():
    """Check the status of the RAG system"""
    try:
        from direct_rag import client
        collections = client.get_collections()
        
        status_info = {
            'status': 'connected',
            'collections': []
        }
        
        for collection in collections.collections:
            info = client.get_collection(collection.name)
            status_info['collections'].append({
                'name': collection.name,
                'vectors': info.points_count
            })
        
        return jsonify(status_info)
        
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500


@app.route('/api/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({'status': 'healthy', 'service': 'Aurora RAG'})


if __name__ == '__main__':
    print("\n" + "═" * 60)
    print("  🌟 AURORA RAG - Clinical AI Assistant")
    print("═" * 60)
    print("\n  Starting server at http://localhost:5000")
    print("  Press Ctrl+C to stop\n")
    
    app.run(debug=True, host='0.0.0.0', port=5000)
