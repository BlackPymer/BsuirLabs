#include "personnel_processing_module.hpp"

#include "agent/search_department_executors_agent.hpp"

SC_MODULE_REGISTER(PersonnelProcessingModule)
    ->Agent<SearchDepartmentExecutorsAgent>();
