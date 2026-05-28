# data/

Place the six historical disaster CSV files here before running the pipeline:

| Filename                    | Disaster Type |
|-----------------------------|---------------|
| Drought_clean.csv           | Drought       |
| Earthquake_clean.csv        | Earthquake    |
| Eruption_clean.csv          | Volcano       |
| Flood_clean.csv             | Flood         |
| Forest_Fires_clean.csv      | Wildfire      |
| Tropical_Cyclone_clean.csv  | Cyclone       |

The pipeline (`DisasterPipeline`) will look for these files in this directory by default.
Override with the `DATA_DIR` environment variable if needed.
