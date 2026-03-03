meta {
    name: "dedup_records"
    version: "1.0.0"
    domain: "data.processing"
    description: "Deduplicate records by key field, keeping the most recent entry"
}

context {
    knowledge {
        "Records are dictionaries with an 'id' field and a 'timestamp' field"
        "When duplicates exist, keep the record with the latest timestamp"
        "Output order should be stable: preserve first-seen order of unique keys"
    }
    assumptions {
        "All records have both 'id' and 'timestamp' fields"
        "Timestamps are ISO 8601 strings that sort lexicographically"
        "The 'id' field uniquely identifies logical records across duplicates"
    }
}

type Record {
    id: String[1..255]              -> "Unique identifier for the record"
    timestamp: String               -> "ISO 8601 timestamp"
    data: String                    -> "Payload data"
}

intent dedup_records {
    description: "Remove duplicate records by id, keeping only the most recent entry by timestamp for each unique id. Preserve the first-seen order of unique ids in the output."

    inputs {
        records: List<Record>       -> "Input records, may contain duplicates"
    }

    outputs {
        deduped: List<Record>       -> "Deduplicated records, one per unique id"
    }

    constraints {
        require: len(records) >= 0
            else: "Input must be a valid list"
    }

    guarantees {
        assert: len(deduped) <= len(records)
            tag: "no_growth"
            reason: "Deduplication can only reduce or maintain count"

        assert: len(set(r.id for r in deduped)) == len(deduped)
            tag: "unique_keys"
            reason: "Output must have no duplicate ids"

        assert: all(r in records for r in deduped)
            tag: "no_fabrication"
            reason: "Every output record must exist verbatim in the input"

        assert: for each unique id, the kept record has the max timestamp among all input records with that id
            tag: "kept_latest"
            reason: "For each id, we keep the record with the latest timestamp"

        assert: the order of first appearance of each unique id in the input is preserved in the output
            tag: "stable_ordering"
            reason: "First-seen order of unique ids is preserved"
    }

    implementation {
        # Filled by pact compile
    }

    explain {
        # Filled by pact compile
    }

    feedback {
        # Accumulates over time
    }
}
