import os
import pandas as pd
import json

from influxdb_client import InfluxDBClient


def _test_connection():

    url = os.getenv("INFLUX_URL")
    token = os.getenv("INFLUX_TOKEN")
    org = os.getenv("INFLUX_ORG")

    with InfluxDBClient(url=url, token=token, org=org) as client:
        health = client.health()
        print(f"InfluxDB status: {health.status}")


def load_metadata(scope):

    # Retrieve assessment stop and time series names
    stop_flux = scope.stop.isoformat()
    names_flux = json.dumps(list(scope.names), ensure_ascii=False)

    client = InfluxDBClient(
        url=os.getenv("INFLUX_URL"),
        token=os.getenv("INFLUX_TOKEN"),
        org=os.getenv("INFLUX_ORG"),
    )

    try:
        query = rf'''
        import "array"
        
        names = {names_flux}

        writer = (x) => {{
            data =from(bucket: "{os.getenv("INFLUX_BUCKET")}")
                |> range(start: 0, stop: {stop_flux})
                |> filter(fn: (r) => r["_measurement"] == "bde")
                |> filter(fn: (r) => r["Generic_Name"] == x )
                |> last()
                |> drop(columns: ["ident"])  // drop column with identifyable information
                |> yield(name: x)
            return data |> count()
            }}

        aux = names
        |> array.map(fn: (x) => ({{rowcount:writer(x)}}))
        '''

        tables = client.query_api().query(query)

        rows = []

        for table in tables:
            for record in table.records:
                row = dict(record.values)

                # Remove irrelevant Influx attribtues
                for col in [
                    "result",
                    "table",
                    "_time",
                    "_value",
                    "_field",
                    "_measurement",
                ]:
                    row.pop(col, None)

                rows.append(row)

        metadata_df = pd.DataFrame(rows)
        print("\nLoading metadata...")
        print(f"Retrieved {len(metadata_df)} records.\n")

        return metadata_df

    finally:
        client.close()


def load_timeseries_data(scope, batch_size=50):

    # Retrieve assessment period and time series names
    start_flux = scope.start.isoformat()
    stop_flux = scope.stop.isoformat()
    names = list(scope.names)

    # Split names into batches
    batches = [
        names[i:i + batch_size]
        for i in range(0, len(names), batch_size)
    ]

    client = InfluxDBClient(
        url=os.getenv("INFLUX_URL"),
        token=os.getenv("INFLUX_TOKEN"),
        org=os.getenv("INFLUX_ORG"),
    )

    batch_data = []
    total_records = 0

    print("Loading time series data in batches:")

    try:
        query_api = client.query_api()

        for batch_number, batch in enumerate(batches, start=1):

            print(
                f"Loading batch {batch_number}/{len(batches)} "
                f"({len(batch)} time series)..."
            )

            names_flux = json.dumps(batch, ensure_ascii=False)

            query = f'''
            import "array"

            names = {names_flux}

            writer = (x) => {{
                data = from(bucket: "{os.getenv("INFLUX_BUCKET")}")
                    |> range(start: {start_flux}, stop: {stop_flux})
                    |> filter(fn: (r) => r["_measurement"] == "bde")
                    |> filter(fn: (r) => r["Generic_Name"] == x )
                    |> drop(columns: ["ident", "_measurement", "_start", "_stop"])
                    |> yield(name: x)
                return data |> count()
                }}

            aux = names
            |> array.map(fn: (x) => ({{rowcount:writer(x)}}))
            '''

            rows = []

            # Stream records into the current batch
            for record in query_api.query_stream(query):

                row = {
                    key: value
                    for key, value in record.values.items()
                    if key not in ["result", "table"]
                }

                rows.append(row)

            # Convert current batch into df
            batch_df = pd.DataFrame(rows)
            batch_data.append(batch_df)

            record_count = len(batch_df)
            total_records += record_count

            print(f"  Retrieved {record_count} records.")

    finally:
        client.close()

    # Combine all batches
    if batch_data:
        timeseries_df = pd.concat(batch_data, ignore_index=True)
    else:
        timeseries_df = pd.DataFrame()

    print("\nRetrieved timeseries data:")
    print(f"Total records retrieved: {total_records}")
    print(f"Final DataFrame shape: {timeseries_df.shape}")

    memory_usage_mb = (
        timeseries_df.memory_usage(deep=True).sum() / 1024**2
    )

    print(f"DataFrame memory usage: {memory_usage_mb:.2f} MB")

    return timeseries_df


def load_timeseries_types(scope, batch_size=50):

    # Retrieve assessment period and time series names
    start_flux = scope.start.isoformat()
    stop_flux = scope.stop.isoformat()
    names = list(scope.names)

    columns = [
        "Generic_Name",
        "_field",
        "actual_type",
        "datapoint_count"
    ]

    if not names:
        return pd.DataFrame(columns=columns)

    # Split names into batches
    batches = [
        names[i:i + batch_size]
        for i in range(0, len(names), batch_size)
    ]

    client = InfluxDBClient(
        url=os.getenv("INFLUX_URL"),
        token=os.getenv("INFLUX_TOKEN"),
        org=os.getenv("INFLUX_ORG"),
    )

    batch_results = []
    total_records = 0

    print("\nLoading type data in batches:")

    try:
        query_api = client.query_api()

        for batch_number, batch in enumerate(batches, start=1):

            print(
                f"Loading batch {batch_number}/{len(batches)} "
                f"({len(batch)} time series)..."
            )

            names_flux = json.dumps(batch, ensure_ascii=False)

            query = f'''
            import "array"
            import "types"

            names = {names_flux}

            writer = (x) => {{
                data = from(bucket: "{os.getenv("INFLUX_BUCKET")}")
                    |> range(start: {start_flux}, stop: {stop_flux})
                    |> filter(fn: (r) => r["_measurement"] == "bde")
                    |> filter(fn: (r) => r["Generic_Name"] == x )
                    |> keep(columns: ["Generic_Name", "_field", "_value"])
                    |> map(fn: (r) => ({{
                        r with
                        actual_type:
                            if types.isType(v: r._value, type: "int") then "int"
                            else if types.isType(v: r._value, type: "float") then "float"
                            else if types.isType(v: r._value, type: "string") then "string"
                            else if types.isType(v: r._value, type: "bool") then "bool"
                            else "undefined"
                    }}))
                    |> group(columns: ["Generic_Name", "_field", "actual_type"])
                    |> count(column: "_value")
                    |> rename(columns: {{_value: "datapoint_count"}})
                    |> keep(columns: [
                        "Generic_Name",
                        "_field",
                        "actual_type",
                        "datapoint_count"
                    ])
                    |> yield(name: x)
                return data |> count()
                }}

            aux = names
            |> array.map(fn: (x) => ({{rowcount:writer(x)}}))
            '''

            rows = []

            # Stream aggregated results
            for record in query_api.query_stream(query):

                rows.append({
                    "Generic_Name": record.values.get("Generic_Name"),
                    "_field": record.values.get("_field"),
                    "actual_type": record.values.get("actual_type"),
                    "datapoint_count": record.values.get("datapoint_count")
                })

            batch_df = pd.DataFrame(rows, columns=columns)
            batch_results.append(batch_df)

            record_count = len(batch_df)
            total_records += record_count

            print(f"  Retrieved {record_count} type combinations.")

    finally:
        client.close()

    # Combine all batches
    types_df = pd.concat(batch_results, ignore_index=True)

    print("\nRetrieved type data:")
    print(f"Total type combinations retrieved: {total_records}")
    print(f"Final DataFrame shape: {types_df.shape}")

    return types_df


def _load_first_datapoint(names, stop):

    names_flux = json.dumps(names, ensure_ascii=False)

    query = rf'''
    import "array"
    
    names = {names_flux}

    writer = (x) => {{
        data =from(bucket: "{os.getenv("INFLUX_BUCKET")}")
            |> range(start: 0, stop: {stop})
            |> filter(fn: (r) => r["_measurement"] == "bde")
            |> filter(fn: (r) => r["Generic_Name"] == x )
            |> first()
            |> keep(columns: ["Generic_Name", "_time", "_value"])
            |> last()
            |> yield(name: x)
        return data |> count()
        }}

    aux = names
    |> array.map(fn: (x) => ({{rowcount:writer(x)}}))        
    '''

    client = InfluxDBClient(
        url=os.getenv("INFLUX_URL"),
        token=os.getenv("INFLUX_TOKEN"),
        org=os.getenv("INFLUX_ORG"),
    )

    try:
        query_api = client.query_api()

        rows = []

        for record in query_api.query_stream(query):
            rows.append({
                "Generic_Name": record.values.get("Generic_Name"),
                "first": record.values.get("_time"),
            })

    finally:
        client.close()

    return pd.DataFrame(
        rows,
        columns=["Generic_Name", "first"]
    )


def _load_last_datapoint(names, stop):

    names_flux = json.dumps(names, ensure_ascii=False)

    query = rf'''
    import "array"
    
    names = {names_flux}

    writer = (x) => {{
        data =from(bucket: "{os.getenv("INFLUX_BUCKET")}")
            |> range(start: 0, stop: {stop})
            |> filter(fn: (r) => r["_measurement"] == "bde")
            |> filter(fn: (r) => r["Generic_Name"] == x )
            |> last()
            |> keep(columns: ["Generic_Name", "_time", "_value"])
            |> last()
            |> yield(name: x)
        return data |> count()
        }}

    aux = names
    |> array.map(fn: (x) => ({{rowcount:writer(x)}}))        
    '''

    client = InfluxDBClient(
        url=os.getenv("INFLUX_URL"),
        token=os.getenv("INFLUX_TOKEN"),
        org=os.getenv("INFLUX_ORG"),
    )

    try:
        query_api = client.query_api()

        rows = []

        for record in query_api.query_stream(query):
            rows.append({
                "Generic_Name": record.values.get("Generic_Name"),
                "last": record.values.get("_time"),
            })

    finally:
        client.close()

    return pd.DataFrame(
        rows,
        columns=["Generic_Name", "last"]
    )


def load_historical_coverage_data(scope):
    
    names = list(scope.names)
    stop_flux = scope.stop.isoformat()

    print(f"\nLoading historical data for {len(names)} time series...")

    if not names:
        return pd.DataFrame(columns=["first", "last"])

    first_df = _load_first_datapoint(names, stop_flux)
    first_df = first_df.set_index("Generic_Name")

    last_df = _load_last_datapoint(names, stop_flux)
    last_df = last_df.set_index("Generic_Name")

    hist_cov_df = first_df.join(last_df, on="Generic_Name", how='outer')

    print(f"Retrieved {len(hist_cov_df)} records.\n")

    return hist_cov_df