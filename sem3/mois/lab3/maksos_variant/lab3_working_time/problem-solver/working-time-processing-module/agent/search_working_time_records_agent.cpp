#include "search_working_time_records_agent.hpp"

#include <sc-memory/sc_memory.hpp>

#include "keynodes/working_time_keynodes.hpp"

namespace
{
bool IsInstanceOf(
    ScMemoryContext & context,
    ScAddr const & entity,
    ScAddr const & classAddr)
{
    return context.CheckConnector(
        classAddr, entity, ScType::ConstPermPosArc);
}

bool HasRelation(
    ScMemoryContext & context,
    ScAddr const & from,
    ScAddr const & to,
    ScAddr const & relation)
{
    ScIterator5Ptr const iterator = context.CreateIterator5(
        from,
        ScType::ConstCommonArc,
        to,
        ScType::ConstPermPosArc,
        relation);
    return iterator->Next();
}

void AddClassMembership(
    ScMemoryContext & context,
    ScStructure & structure,
    ScAddr const & classAddr,
    ScAddr const & instanceAddr)
{
    ScIterator3Ptr const iterator = context.CreateIterator3(
        classAddr, ScType::ConstPermPosArc, instanceAddr);
    if (iterator->Next())
        structure << iterator->Get(1);
}

}  // namespace

ScAddr SearchWorkingTimeRecordsAgent::GetActionClass() const
{
    return WorkingTimeKeynodes::action_search_working_time_records_cpp;
}

ScResult SearchWorkingTimeRecordsAgent::DoProgram(ScAction & action)
{
    auto const &[departmentAddr, positionAddr] = action.GetArguments<2>();

    if (!m_context.IsElement(departmentAddr))
    {
        m_logger.Error("Department is not specified");
        return action.FinishWithError();
    }
    if (!m_context.IsElement(positionAddr))
    {
        m_logger.Error("Position is not specified");
        return action.FinishWithError();
    }

    if (!IsInstanceOf(
            m_context, departmentAddr, WorkingTimeKeynodes::concept_department))
    {
        m_logger.Error("Specified argument is not a department");
        return action.FinishWithError();
    }
    if (!IsInstanceOf(
            m_context, positionAddr, WorkingTimeKeynodes::concept_position))
    {
        m_logger.Error("Specified argument is not a position");
        return action.FinishWithError();
    }

    m_logger.Debug("Searching working time records for department and position");

    ScStructure result = m_context.GenerateStructure();
    result << WorkingTimeKeynodes::concept_employee;

    ScIterator5Ptr const employeesIt = m_context.CreateIterator5(
        ScType::Unknown,
        ScType::ConstCommonArc,
        departmentAddr,
        ScType::ConstPermPosArc,
        WorkingTimeKeynodes::nrel_works_in);

    size_t foundCount = 0;
    while (employeesIt->Next())
    {
        ScAddr const &employeeAddr = employeesIt->Get(0);

        if (!IsInstanceOf(
                m_context,
                employeeAddr,
                WorkingTimeKeynodes::concept_employee))
            continue;

        if (!HasRelation(
                m_context,
                employeeAddr,
                positionAddr,
                WorkingTimeKeynodes::nrel_has_position))
            continue;

        // Дополнительное условие: у сотрудника должен быть задан график работы.
        ScIterator5Ptr const scheduleIt = m_context.CreateIterator5(
            employeeAddr,
            ScType::ConstCommonArc,
            ScType::Unknown,
            ScType::ConstPermPosArc,
            WorkingTimeKeynodes::nrel_has_schedule);

        if (!scheduleIt->Next())
            continue;

        ScAddr const &scheduleAddr = scheduleIt->Get(2);

        if (!result.Has(employeeAddr, ScType::ConstPermPosArc))
        {
            result << employeeAddr;
            AddClassMembership(
                m_context, result, WorkingTimeKeynodes::concept_employee, employeeAddr);
            ++foundCount;
        }

        if (m_context.IsElement(scheduleAddr)
            && !result.Has(scheduleAddr, ScType::ConstPermPosArc))
        {
            if (!result.Has(WorkingTimeKeynodes::concept_schedule, ScType::ConstPermPosArc))
                result << WorkingTimeKeynodes::concept_schedule;
            result << scheduleAddr;
            AddClassMembership(
                m_context, result, WorkingTimeKeynodes::concept_schedule, scheduleAddr);
        }
    }

    m_logger.Debug("Found", foundCount, "matching employees");

    action.SetResult(result);
    return action.FinishSuccessfully();
}