# indexer-cli Specification

## Purpose

Provides an independent Indexer command skeleton that prints a greeting without performing indexing work.

## Requirements

### Requirement: Indexer skeleton starts independently
`pi-gallery indexer` SHALL print `Hello indexer` and exit successfully. It SHALL perform no indexing work.

#### Scenario: Starting the skeleton
- **WHEN** the user runs `pi-gallery indexer`
- **THEN** standard output is `Hello indexer` followed by a newline and the exit code is zero
- **AND** coverage is an integration test of the installed command
