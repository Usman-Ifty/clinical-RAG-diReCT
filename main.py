def main():
    while True:
        print("\n" + "="*50)
        print("       RAG System Menu")
        print("="*50)
        print("1. Check dataset structure")
        print("2. Setup Qdrant collections")
        print("3. Index clinical notes")
        print("4. Index knowledge graphs")
        print("5. Query the system")
        print("6. Evaluate performance")
        print("0. Exit")
        print("="*50)
        
        choice = input("Enter your choice: ").strip()
        
        if choice == "1":
            from direct_rag import check_dataset_structure
            check_dataset_structure()
            
        elif choice == "2":
            from direct_rag import setup_collections
            setup_collections()
            
        elif choice == "3":
            from direct_rag import index_direct_to_qdrant
            num_notes, metadata = index_direct_to_qdrant()
            print(f"Indexed {num_notes} notes")
            
        elif choice == "4":
            from direct_rag import index_knowledge_graphs
            num_kgs = index_knowledge_graphs()
            print(f"Indexed {num_kgs} knowledge graphs")
            
        elif choice == "5":
            from direct_rag import query_direct_rag
            query = input("Enter your query: ")
            k = input("Number of results (default 5): ").strip()
            k = int(k) if k else 5
            answer, notes, kgs = query_direct_rag(query, k=k)
            print("\n--- Answer ---")
            print(answer)
            
        elif choice == "6":
            from direct_rag import RAGEvaluator, client
            evaluator = RAGEvaluator(client)
            query = input("Enter query for evaluation: ")
            gt_ids = input("Ground truth IDs (comma-separated): ")
            ground_truth_ids = [int(x.strip()) for x in gt_ids.split(",")]
            k = input("k value (default 5): ").strip()
            k = int(k) if k else 5
            metrics = evaluator.calculate_retrieval_metrics(
                query=query,
                ground_truth_ids=ground_truth_ids,
                k=k
            )
            print(f"Precision@{k}: {metrics['precision@k']:.4f}")
            
        elif choice == "0":
            print("Goodbye!")
            break
            
        else:
            print("Invalid choice. Please try again.")

if __name__ == "__main__":
    main()