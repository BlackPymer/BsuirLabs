#pragma once

#include <sc-memory/sc_keynodes.hpp>

class WorkingTimeKeynodes : public ScKeynodes
{
public:
    static inline ScKeynode const action_search_working_time_records_cpp{
        "action_search_working_time_records_cpp", ScType::ConstNodeClass};

    static inline ScKeynode const concept_department{
        "concept_department", ScType::ConstNodeClass};
    static inline ScKeynode const concept_position{
        "concept_position", ScType::ConstNodeClass};
    static inline ScKeynode const concept_employee{
        "concept_employee", ScType::ConstNodeClass};
    static inline ScKeynode const concept_staff_employee{
        "concept_staff_employee", ScType::ConstNodeClass};
    static inline ScKeynode const concept_schedule{
        "concept_schedule", ScType::ConstNodeClass};
    static inline ScKeynode const concept_timesheet{
        "concept_timesheet", ScType::ConstNodeClass};
    static inline ScKeynode const concept_working_day{
        "concept_working_day", ScType::ConstNodeClass};
    static inline ScKeynode const concept_mark{
        "concept_mark", ScType::ConstNodeClass};

    static inline ScKeynode const nrel_works_in{
        "nrel_works_in", ScType::ConstNodeNonRole};
    static inline ScKeynode const nrel_has_position{
        "nrel_has_position", ScType::ConstNodeNonRole};
    static inline ScKeynode const nrel_has_schedule{
        "nrel_has_schedule", ScType::ConstNodeNonRole};
    static inline ScKeynode const nrel_relates_to_timesheet{
        "nrel_relates_to_timesheet", ScType::ConstNodeNonRole};
    static inline ScKeynode const nrel_has_mark{
        "nrel_has_mark", ScType::ConstNodeNonRole};
    static inline ScKeynode const nrel_result{
        "nrel_result", ScType::ConstNodeNonRole};
};