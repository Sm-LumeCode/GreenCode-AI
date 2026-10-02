import time

def process_data(data, valid_keys):
    """
    Example function with an inefficient loop to demonstrate GreenCode AI.
    """
    start_time = time.time()
    
    # --- INEFFICIENT BLOCK START ---
    results = []
    for item in data:
        if item in valid_keys:  # Linear search on a list
            results.append(item * 2)
    # --- INEFFICIENT BLOCK END ---
            
    end_time = time.time()
    print(f"Processed {len(results)} items in {end_time - start_time:.4f} seconds")
    return results

if __name__ == "__main__":
    # Generate some dummy data
    print("Generating data...")
    large_data = list(range(1000000))
    keys = list(range(900000, 901000))
    
    print("Processing...")
    process_data(large_data, keys)
