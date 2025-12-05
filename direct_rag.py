from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
import requests
import json
import re
import os
from pathlib import Path
from typing import List, Dict, Tuple
import numpy as np
from collections import defaultdict
from dotenv import load_dotenv

load_dotenv()

QDRANT_URL = os.getenv("QDRANT_URL")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")
JINA_API_KEY = os.getenv("JINA_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

MIMIC_DIRECT_PATH = os.getenv("MIMIC_DIRECT_PATH", "./mimic-iv-ext-direct-1.0.0")
KNOWLEDGE_GRAPHS_PATH = os.getenv("KNOWLEDGE_GRAPHS_PATH", f"{MIMIC_DIRECT_PATH}/Diagnosis_flowchart")
ANNOTATED_SAMPLES_PATH = os.getenv("ANNOTATED_SAMPLES_PATH", f"{MIMIC_DIRECT_PATH}/Finished")

SECTION_NAMES = {
    'input1': 'Chief Complaint',
    'input2': 'History of Present Illness',
    'input3': 'Past Medical History',
    'input4': 'Physical Examination',
    'input5': 'Medications',
    'input6': 'Pertinent Results'
}

client = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY)
print("Connected to Qdrant Cloud!")


def get_jina_embeddings(texts, task="text-matching", dimensions=1024):
    texts = [t if t else "" for t in texts]
    payload = {
        "model": "jina-embeddings-v4",
        "task": task,
        "dimensions": dimensions,
        "input": [{"text": str(t)} for t in texts]
    }
    response = requests.post(
        "https://api.jina.ai/v1/embeddings",
        json=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {JINA_API_KEY}"
        },
        timeout=120
    )
    response.raise_for_status()
    return [item['embedding'] for item in response.json()['data']]


def setup_collections():
    try:
        client.create_collection(
            collection_name="direct_clinical_notes",
            vectors_config=VectorParams(size=1024, distance=Distance.COSINE)
        )
        print("Created 'direct_clinical_notes' collection")
    except Exception as e:
        print(f"Collection exists or error: {e}")
    
    try:
        client.create_collection(
            collection_name="direct_knowledge_graphs",
            vectors_config=VectorParams(size=1024, distance=Distance.COSINE)
        )
        print("Created 'direct_knowledge_graphs' collection")
    except Exception as e:
        print(f"Collection exists or error: {e}")


def load_direct_json(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    input_content = {}
    for key in ['input1', 'input2', 'input3', 'input4', 'input5', 'input6']:
        if key in data:
            input_content[key] = data[key]
    
    chain = []
    record_node = {}
    
    for key, value in data.items():
        if key.startswith('input'):
            continue
        
        if '$' in key and isinstance(value, dict):
            parts = key.split('$')
            disease_part = parts[0]
            node_type_part = parts[1] if len(parts) > 1 else ''
            
            if 'Intermedia' in node_type_part:
                chain.append(disease_part)
            
            record_node[key] = {
                'content': disease_part,
                'type': 'Intermedia' if 'Intermedia' in node_type_part else 'Unknown',
                'children': value
            }
            
            _extract_nested_annotations(value, record_node, disease_part)
    
    return record_node, input_content, chain


def _extract_nested_annotations(node, record_node, parent_diagnosis):
    if not isinstance(node, dict):
        return
    
    for key, value in node.items():
        if '$' in key:
            parts = key.split('$')
            content = parts[0]
            node_type_part = parts[1] if len(parts) > 1 else ''
            
            node_info = {
                'content': content,
                'parent_diagnosis': parent_diagnosis,
                'children': value
            }
            
            if 'Cause' in node_type_part:
                node_info['type'] = 'Cause'
            elif 'Input' in node_type_part:
                node_info['type'] = 'Input'
                match = re.search(r'Input(\d+)', node_type_part)
                if match:
                    node_info['region'] = f"input{match.group(1)}"
            elif 'Intermedia' in node_type_part:
                node_info['type'] = 'Intermedia'
            
            record_node[key] = node_info
            
            if isinstance(value, dict):
                _extract_nested_annotations(value, record_node, parent_diagnosis)


def deduction_assemble_simple(record_node):
    deductions = {}
    
    for key, node in record_node.items():
        if not isinstance(node, dict):
            continue
            
        node_type = node.get('type', '')
        
        if node_type == 'Input':
            observation = node.get('content', '')
            region = node.get('region', 'unknown')
            parent_diagnosis = node.get('parent_diagnosis', '')
            
            rationale = ''
            for other_key, other_node in record_node.items():
                if not isinstance(other_node, dict):
                    continue
                if other_node.get('type') == 'Cause':
                    children = other_node.get('children', {})
                    if key in children or (isinstance(children, dict) and any(key in str(k) for k in children.keys())):
                        rationale = other_node.get('content', '')
                        break
            
            if observation and parent_diagnosis:
                deductions[observation] = [rationale, region, parent_diagnosis]
    
    if not deductions:
        deductions = _extract_deductions_from_nested(record_node)
    
    return deductions


def _extract_deductions_from_nested(record_node):
    deductions = {}
    
    for key, node in record_node.items():
        if not isinstance(node, dict):
            continue
        
        if node.get('type') == 'Intermedia':
            diagnosis = node.get('content', '')
            children = node.get('children', {})
            
            for cause_key, cause_value in children.items() if isinstance(children, dict) else []:
                if '$Cause' in cause_key:
                    rationale = cause_key.split('$')[0]
                    
                    if isinstance(cause_value, dict):
                        for input_key, input_value in cause_value.items():
                            if '$Input' in input_key:
                                observation = input_key.split('$')[0]
                                match = re.search(r'Input(\d+)', input_key)
                                region = f"input{match.group(1)}" if match else 'unknown'
                                deductions[observation] = [rationale, region, diagnosis]
    
    return deductions


def index_direct_to_qdrant(samples_dir=None):
    if samples_dir is None:
        samples_dir = ANNOTATED_SAMPLES_PATH
    
    samples_path = Path(samples_dir)
    if not samples_path.exists():
        print(f"ERROR: Directory '{samples_dir}' not found!")
        print(f"Please update ANNOTATED_SAMPLES_PATH to point to your 'Finished' folder")
        return 0, []
    
    points = []
    point_id = 0
    indexed_metadata = []
    
    print(f"\n{'='*60}")
    print("INDEXING DiReCT CLINICAL NOTES FROM FINISHED FOLDER")
    print(f"{'='*60}\n")
    print(f"Scanning: {samples_path}\n")
    
    all_json_files = list(samples_path.rglob("*.json"))
    total_files = len(all_json_files)
    
    print(f"Found {total_files} JSON files to process\n")
    
    processed = 0
    current_category = None
    
    for note_file in all_json_files:
        try:
            relative_path = note_file.relative_to(samples_path)
            parts = relative_path.parts
            
            disease_cat = parts[0] if len(parts) >= 1 else "Unknown"
            
            if len(parts) >= 3:
                pdd_cat = parts[1]
            elif len(parts) == 2:
                pdd_cat = disease_cat
            else:
                pdd_cat = "Unknown"
            
            if disease_cat != current_category:
                current_category = disease_cat
                print(f"Processing disease category: {disease_cat}")
            
            record_node, input_content, chain = load_direct_json(str(note_file))
            GT = deduction_assemble_simple(record_node)
            
            sections = []
            for key, name in SECTION_NAMES.items():
                content = input_content.get(key, '')
                if content and content.strip():
                    sections.append(f"{name}:\n{content}")
            
            full_text = "\n\n".join(sections)
            
            if not full_text.strip():
                print(f"  ⚠ Skipping empty note: {note_file.name}")
                continue
            
            embedding = get_jina_embeddings([full_text], task="text-matching", dimensions=1024)[0]
            
            deductions_list = []
            observations = []
            diagnoses = []
            
            for obs, details in GT.items():
                if len(details) >= 3:
                    z, r, d = details[0], details[1], details[2]
                    deductions_list.append({
                        'observation': obs,
                        'rationale': z,
                        'region': r,
                        'diagnosis': d
                    })
                    observations.append(obs)
                    diagnoses.append(d)
            
            payload = {
                "disease_category": disease_cat,
                "pdd": pdd_cat,
                "file_name": note_file.name,
                "file_path": str(note_file),
                "diagnostic_chain": chain,
                "full_text": full_text,
                "input_content": input_content,
                "deductions": deductions_list,
                "observations": observations,
                "diagnoses": diagnoses,
                "num_deductions": len(GT),
                "type": "clinical_note"
            }
            
            point = PointStruct(id=point_id, vector=embedding, payload=payload)
            
            points.append(point)
            indexed_metadata.append({
                'id': point_id,
                'file': str(note_file),
                'chain': chain,
                'deductions': deductions_list
            })
            point_id += 1
            processed += 1
            
            if len(points) >= 20:
                client.upsert(collection_name="direct_clinical_notes", points=points)
                print(f"  Uploaded batch | Progress: {processed}/{total_files}")
                points = []
                
        except Exception as e:
            print(f"  ✗ Error: {note_file.name}: {e}")
            import traceback
            traceback.print_exc()
    
    if points:
        client.upsert(collection_name="direct_clinical_notes", points=points)
    
    print(f"\n{'='*60}")
    print(f"INDEXED {processed} CLINICAL NOTES!")
    print(f"{'='*60}\n")
    
    return processed, indexed_metadata


def index_knowledge_graphs(kg_dir=None):
    if kg_dir is None:
        kg_dir = KNOWLEDGE_GRAPHS_PATH
    
    kg_path = Path(kg_dir)
    if not kg_path.exists():
        print(f"ERROR: Directory '{kg_dir}' not found!")
        print(f"Please update KNOWLEDGE_GRAPHS_PATH to point to your 'Diagnosis_flowchart' folder")
        return 0
    
    points = []
    point_id = 0
    
    print(f"\n{'='*60}")
    print("INDEXING KNOWLEDGE GRAPHS FROM DIAGNOSIS_FLOWCHART")
    print(f"{'='*60}\n")
    print(f"Scanning: {kg_path}\n")
    
    kg_files = list(kg_path.glob("*.json"))
    print(f"Found {len(kg_files)} knowledge graph files\n")
    
    for kg_file in kg_files:
        try:
            with open(kg_file, 'r', encoding='utf-8') as f:
                kg_data = json.load(f)
            
            disease_name = kg_file.stem
            
            knowledge_sections = [f"Disease Category: {disease_name}\n"]
            
            diagnostic = kg_data.get('diagnostic', {})
            knowledge = kg_data.get('knowledge', {})
            
            knowledge_sections.append("\nDiagnostic Procedure:")
            knowledge_sections.append(json.dumps(diagnostic, indent=2))
            
            knowledge_sections.append("\nDiagnostic Knowledge:")
            for stage, details in knowledge.items():
                knowledge_sections.append(f"\n{stage}:")
                if isinstance(details, dict):
                    for key, value in details.items():
                        knowledge_sections.append(f"  {key}: {value}")
                else:
                    knowledge_sections.append(f"  {details}")
            
            knowledge_text = "\n".join(knowledge_sections)
            
            embedding = get_jina_embeddings([knowledge_text], task="text-matching", dimensions=1024)[0]
            
            point = PointStruct(
                id=point_id,
                vector=embedding,
                payload={
                    "disease": disease_name,
                    "knowledge_text": knowledge_text,
                    "diagnostic_tree": diagnostic,
                    "knowledge_premises": knowledge,
                    "type": "knowledge_graph"
                }
            )
            
            points.append(point)
            point_id += 1
            print(f"  Indexed: {disease_name}")
            
        except Exception as e:
            print(f"  ✗ Error: {kg_file.name}: {e}")
    
    if points:
        client.upsert(collection_name="direct_knowledge_graphs", points=points)
    
    print(f"\n{'='*60}")
    print(f"INDEXED {point_id} KNOWLEDGE GRAPHS!")
    print(f"{'='*60}\n")
    
    return point_id


def query_direct_rag(query, k=5, use_gemini=True):
    print(f"\nQuery: {query}")
    
    query_embedding = get_jina_embeddings([query], task="retrieval.query", dimensions=1024)[0]
    
    notes_response = client.query_points(
        collection_name="direct_clinical_notes",
        query=query_embedding,
        limit=k,
        with_payload=True
    )
    notes_results = notes_response.points
    
    kg_response = client.query_points(
        collection_name="direct_knowledge_graphs",
        query=query_embedding,
        limit=3,
        with_payload=True
    )
    kg_results = kg_response.points
    
    context = "=== RELEVANT CLINICAL NOTES ===\n\n"
    for idx, hit in enumerate(notes_results, 1):
        context += f"[Note {idx}] {hit.payload.get('pdd', 'Unknown')}\n"
        context += f"Disease: {hit.payload.get('disease_category', 'Unknown')}\n"
        context += f"Chain: {' → '.join(hit.payload.get('diagnostic_chain', []))}\n"
        context += f"Score: {hit.score:.4f}\n\n"
        
        if hit.payload.get('deductions'):
            context += "Key Deductions:\n"
            for ded in hit.payload['deductions'][:3]:
                context += f"  • Obs: {ded['observation'][:100]}...\n"
                context += f"    → Diagnosis: {ded['diagnosis']}\n"
        context += "\n" + "-"*60 + "\n\n"
    
    context += "\n=== MEDICAL KNOWLEDGE ===\n\n"
    for hit in kg_results:
        context += f"{hit.payload.get('knowledge_text', '')}\n\n"
    
    if not use_gemini:
        return context, notes_results, kg_results
    
    try:
        import google.generativeai as genai
        genai.configure(api_key=GEMINI_API_KEY)
        model = genai.GenerativeModel('gemini-2.0-flash')
        
        prompt = f"""You are a clinical AI assistant with expertise in diagnostic reasoning.

Retrieved Context:
{context}

Query: {query}

Provide a comprehensive clinical answer with:
1. Direct answer to the query
2. Supporting evidence from clinical notes
3. Diagnostic reasoning explanation
4. Relevant differential diagnoses if applicable"""
        
        response = model.generate_content(prompt)
        return response.text, notes_results, kg_results
        
    except Exception as e:
        print(f"Error with Gemini: {e}")
        return context, notes_results, kg_results


class RAGEvaluator:
    def __init__(self, qdrant_client):
        self.client = qdrant_client
        
    def calculate_retrieval_metrics(self, query, ground_truth_ids, k=5):
        query_embedding = get_jina_embeddings([query], task="retrieval.query", dimensions=1024)[0]
        
        response = self.client.query_points(
            collection_name="direct_clinical_notes",
            query=query_embedding,
            limit=k,
            with_payload=True
        )
        results = response.points
        
        retrieved_ids = [hit.id for hit in results]
        relevant_retrieved = [doc_id for doc_id in retrieved_ids if doc_id in ground_truth_ids]
        
        precision_at_k = len(relevant_retrieved) / k if k > 0 else 0
        recall_at_k = len(relevant_retrieved) / len(ground_truth_ids) if ground_truth_ids else 0
        
        mrr = 0
        for idx, doc_id in enumerate(retrieved_ids, 1):
            if doc_id in ground_truth_ids:
                mrr = 1 / idx
                break
        
        dcg = sum([1 / np.log2(idx + 2) if doc_id in ground_truth_ids else 0 
                   for idx, doc_id in enumerate(retrieved_ids)])
        idcg = sum([1 / np.log2(idx + 2) for idx in range(min(len(ground_truth_ids), k))])
        ndcg = dcg / idcg if idcg > 0 else 0
        
        return {
            'precision@k': precision_at_k,
            'recall@k': recall_at_k,
            'mrr': mrr,
            'ndcg@k': ndcg,
            'retrieved_ids': retrieved_ids,
            'relevant_retrieved': relevant_retrieved
        }
    
    def evaluate_diagnosis_accuracy(self, predicted_diagnosis, ground_truth_chain):
        predicted = predicted_diagnosis.lower().strip()
        
        exact_match = any(pred.lower() in predicted for pred in ground_truth_chain)
        partial_match = any(
            any(word in predicted for word in pred.lower().split()) 
            for pred in ground_truth_chain
        )
        
        position_score = 0
        for idx, diagnosis in enumerate(ground_truth_chain):
            if diagnosis.lower() in predicted:
                position_score = 1 - (idx / len(ground_truth_chain))
                break
        
        return {
            'exact_match': exact_match,
            'partial_match': partial_match,
            'position_score': position_score
        }


def check_dataset_structure():
    print(f"\n{'='*60}")
    print("CHECKING DATASET STRUCTURE")
    print(f"{'='*60}\n")
    
    base_path = Path(MIMIC_DIRECT_PATH)
    kg_path = Path(KNOWLEDGE_GRAPHS_PATH)
    samples_path = Path(ANNOTATED_SAMPLES_PATH)
    
    print(f"Base path: {base_path}")
    print(f"  Exists: {base_path.exists()}\n")
    
    print(f"Knowledge Graphs: {kg_path}")
    print(f"  Exists: {kg_path.exists()}")
    if kg_path.exists():
        kg_files = list(kg_path.glob("*.json"))
        print(f"  JSON files: {len(kg_files)}")
        if kg_files:
            print(f"  Sample: {kg_files[0].name}")
    print()
    
    print(f"Annotated Samples: {samples_path}")
    print(f"  Exists: {samples_path.exists()}")
    if samples_path.exists():
        disease_cats = [d for d in samples_path.iterdir() if d.is_dir()]
        print(f"  Disease categories: {len(disease_cats)}")
        if disease_cats:
            print(f"  Sample category: {disease_cats[0].name}")
            pdd_cats = [p for p in disease_cats[0].iterdir() if p.is_dir()]
            if pdd_cats:
                print(f"  Sample PDD: {pdd_cats[0].name}")
                notes = list(pdd_cats[0].glob("*.json"))
                print(f"  Sample notes: {len(notes)}")
    print()


def check_collections():
    collections = client.get_collections()
    
    print(f"\n{'='*60}")
    print("QDRANT COLLECTIONS STATUS")
    print(f"{'='*60}\n")
    
    for collection in collections.collections:
        info = client.get_collection(collection.name)
        print(f"Collection: {collection.name}")
        print(f"  Vectors: {info.points_count}")
        print(f"  Dimensions: {info.config.params.vectors.size}")
        print()


def main():
    print("\n" + "="*60)
    print("Step 0: Checking dataset structure...")
    check_dataset_structure()
    
    print("\nStep 1: Setting up Qdrant collections...")
    setup_collections()
    
    print("\nStep 2: Indexing clinical notes from 'Finished' folder...")
    num_notes, metadata = index_direct_to_qdrant()
    
    print("\nStep 3: Indexing knowledge graphs from 'Diagnosis_flowchart'...")
    num_kgs = index_knowledge_graphs()
    
    check_collections()
    
    print("\n" + "="*60)
    print("SAMPLE QUERIES")
    print("="*60 + "\n")
    
    sample_queries = [
        "What are the diagnostic criteria for Heart Failure?",
        "What symptoms indicate Hemorrhagic Stroke?",
        "How to differentiate HFrEF from HFpEF?"
    ]
    
    for query in sample_queries:
        answer, _, _ = query_direct_rag(query, k=3, use_gemini=True)
        print(f"\nAnswer: {answer[:500]}...\n")
        print("-"*60)


if __name__ == "__main__":
    print("IMPORTANT: Update these paths at the top of the script:")
    print(f"  MIMIC_DIRECT_PATH = '{MIMIC_DIRECT_PATH}'")
    print(f"  KNOWLEDGE_GRAPHS_PATH = '{KNOWLEDGE_GRAPHS_PATH}'")
    print(f"  ANNOTATED_SAMPLES_PATH = '{ANNOTATED_SAMPLES_PATH}'")
    print()
    
    main()