meta {
    name: "voicenotes"
    version: "0.2.0"
    domain: "productivity.voice"
    description: "Universal voice-to-structured-notes app. Records, transcribes, and extracts categorized tasks, decisions, questions, risks, and ideas from any conversation — personal thoughts, team meetings, or client sessions."
}

context {
    knowledge {
        "This app serves three distinct use cases: personal note-taking (solo thoughts while walking/driving), team meeting capture (action items and decisions), and professional client/patient sessions (structured clinical or business notes)"
        "Action items follow phrases like 'lets do', 'we should', 'can you', 'I will', 'make sure to', 'need to', 'have to', 'assigned to', 'take care of'"
        "Deadlines are often implicit: 'by Friday', 'end of week', 'before the meeting', 'tomorrow', 'next Monday', 'end of day', 'ASAP'"
        "DECISIONS are the most important category — signaled by 'we decided', 'the plan is', 'lets go with', 'agreed', 'going forward', 'final answer'"
        "QUESTIONS are unresolved items — signaled by '?', 'should we', 'what about', 'how do we', 'do we need', 'open question'"
        "RISKS are potential problems — signaled by 'concern', 'worry', 'risk', 'blocker', 'might fail', 'what if', 'careful about'"
        "IDEAS are suggestions not yet committed to — signaled by 'what if we', 'maybe we could', 'idea', 'brainstorm', 'worth exploring'"
        "FOLLOWUPS are items that need future attention but are not immediate tasks — 'circle back', 'revisit', 'check on this later', 'keep an eye on'"
        "Categorization accuracy is the top priority — a decision misclassified as an idea loses its authority, a risk misclassified as a question loses its urgency"
        "For personal notes: the speaker is always the user, there are no assignees, and tasks are self-assigned"
        "For meetings: multiple speakers, tasks often have explicit or implied assignees"
        "For client sessions: notes should be professional, structured, and suitable for records"
    }
    assumptions {
        "Input can be raw audio (microphone or uploaded file) or pre-existing text transcript"
        "Audio transcription is handled upstream — this intent processes text transcripts"
        "The transcript may contain filler words, half-sentences, crosstalk, and informal language"
        "Speaker labels may or may not be present"
        "The transcript is in English"
        "The user wants a web and mobile accessible interface"
    }
}

type TaskItem {
    title: String[1..200]               -> "Short actionable description starting with a verb"
    assignee: String                    -> "Person responsible, or 'self' for personal notes, or 'unassigned'"
    deadline: String                    -> "Extracted deadline in natural language, or 'none'"
    priority: String["high" | "medium" | "low"]  -> "Inferred from urgency language and context"
    source_quote: String                -> "Exact sentence from the transcript this was extracted from"
}

type KeyInsight {
    summary: String[1..500]             -> "One-sentence summary of the insight"
    category: String["decision" | "question" | "risk" | "idea" | "followup"]
    confidence: String["high" | "medium" | "low"]  -> "How confident the categorization is"
    source_quote: String                -> "Exact sentence from the transcript this was extracted from"
}

type ConversationType {
    detected_type: String["personal" | "meeting" | "client_session" | "unknown"]
    speaker_count: String               -> "Estimated number of distinct speakers"
    formality: String["casual" | "professional" | "formal"]
}

intent extract_voicenotes {
    description: "Analyze a conversation transcript and produce structured notes. First detect the conversation type (personal/meeting/client). Then extract: (1) action items with assignees, deadlines, and priority, (2) key insights categorized precisely as decisions, questions, risks, ideas, or followups — categorization accuracy is the top priority, (3) a concise executive summary, and (4) the detected conversation metadata. Every extracted item must trace back to an exact quote in the transcript."

    inputs {
        transcript: String              -> "Full conversation transcript, may include speaker labels"
    }

    outputs {
        conversation_type: ConversationType -> "Detected type of conversation"
        tasks: List<TaskItem>           -> "Action items found in the conversation"
        insights: List<KeyInsight>      -> "Key decisions, questions, risks, ideas, followups"
        summary: String                 -> "2-4 sentence executive summary"
    }

    constraints {
        require: len(transcript) > 10
            else: "Transcript too short to analyze"

        require: every insight must be categorized as exactly one of decision/question/risk/idea/followup
            reason: "Categorization accuracy is the top priority — no ambiguous or dual categories"

        require: tasks must start with an action verb in the title
            reason: "Task titles like 'the report' are useless — 'Write the report' is actionable"

        forbid: fabricating quotes not present in the transcript
            reason: "Every source_quote must be a substring of the original transcript"

        forbid: categorizing a clear decision as an idea or question
            reason: "Decisions carry authority — misclassifying them undermines the notes"

        prefer: include confidence level for each insight categorization
            reason: "When categorization is uncertain, flag it so the user can review"
    }

    guarantees {
        assert: all(task.source_quote in transcript for task in tasks)
            tag: "traceable_tasks"
            reason: "Every task must link back to something actually said"

        assert: all(insight.source_quote in transcript for insight in insights)
            tag: "traceable_insights"
            reason: "Every insight must link back to something actually said"

        assert: len(summary) < len(transcript)
            tag: "actually_summarized"
            reason: "Summary must be shorter than the original transcript"

        assert: len(summary) > 20
            tag: "meaningful_summary"
            reason: "Summary must be substantive, not empty or trivial"

        assert: all(task.title and len(task.title) > 3 for task in tasks)
            tag: "no_empty_tasks"
            reason: "Task titles must be meaningful"

        assert: all(insight.category in ['decision', 'question', 'risk', 'idea', 'followup'] for insight in insights)
            tag: "valid_categories"
            reason: "Every insight must have exactly one valid category"

        assert: all(insight.confidence in ['high', 'medium', 'low'] for insight in insights)
            tag: "confidence_present"
            reason: "Every insight must declare its categorization confidence"

        assert: conversation_type.detected_type in ['personal', 'meeting', 'client_session', 'unknown']
            tag: "valid_conversation_type"
            reason: "Conversation type must be one of the defined categories"
    }

    implementation {
        # Filled by pact compile — AI generates this
    }

    explain {
        # Filled by pact compile — AI documents categorization logic
    }

    feedback {
        # Accumulates over time as categorization errors are found
    }
}
