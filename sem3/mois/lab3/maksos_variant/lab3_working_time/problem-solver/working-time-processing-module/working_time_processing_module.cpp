#include "working_time_processing_module.hpp"

#include "agent/search_working_time_records_agent.hpp"

SC_MODULE_REGISTER(WorkingTimeProcessingModule)
    ->Agent<SearchWorkingTimeRecordsAgent>();