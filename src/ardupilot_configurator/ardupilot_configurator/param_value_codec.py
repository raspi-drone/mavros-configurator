from rcl_interfaces.msg import ParameterType, ParameterValue


def extract_value(value):
    if value.type == ParameterType.PARAMETER_BOOL:
        return value.bool_value
    elif value.type == ParameterType.PARAMETER_INTEGER:
        return value.integer_value
    elif value.type == ParameterType.PARAMETER_DOUBLE:
        return value.double_value
    elif value.type == ParameterType.PARAMETER_STRING:
        return value.string_value
    elif value.type == ParameterType.PARAMETER_STRING_ARRAY:
        return list(value.string_array_value) if value.string_array_value else list(value.integer_array_value)
    else:
        return None


def make_parameter_value(value):
    parameter_value = ParameterValue()
    if isinstance(value, bool):
        parameter_value.type = ParameterType.PARAMETER_BOOL
        parameter_value.bool_value = value
    elif isinstance(value, int):
        parameter_value.type = ParameterType.PARAMETER_INTEGER
        parameter_value.integer_value = value
    elif isinstance(value, float):
        parameter_value.type = ParameterType.PARAMETER_DOUBLE
        parameter_value.double_value = value
    elif isinstance(value, str):
        parameter_value.type = ParameterType.PARAMETER_STRING
        parameter_value.string_value = value
    else:
        raise ValueError(f'Unsupported parameter value type: {type(value)}')
    return parameter_value
