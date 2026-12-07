"""Old notes must not lock Joe out, and a forced charge is nothing to put back."""

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from tests.test_control import (
    berlin,  # noqa: F401
    configured,
    fronius_battery,
    install_devices,
    make_executor,
    night_plan,
)


def put(hass: HomeAssistant, entity_id: str, value: str) -> None:
    hass.states.async_set(entity_id, value, hass.states.get(entity_id).attributes)


async def test_a_reset_by_someone_else_does_not_lock_the_next_night(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to("2026-10-04T01:00:00+02:00")
    install_devices(hass)
    config = configured(fronius_battery())
    executor, holder = await make_executor(hass, config, night_plan(dt_util.now()))
    await executor.async_check()
    await executor.async_check()
    put(hass, "number.discharge_limit", "100")
    put(hass, "switch.discharge_limit", "off")
    await executor.async_check()
    assert "number.discharge_limit" in executor.data["external"]
    freezer.move_to("2026-10-04T05:01:00+02:00")
    await executor.async_check()
    # A note left over from the day, as an update finds it.
    executor.data["written"]["number.discharge_limit"] = {
        "value": 0.0,
        "at": "2026-10-04T07:44:00+02:00",
        "confirmed": True,
    }
    freezer.move_to("2026-10-05T01:00:00+02:00")
    holder["plan"] = night_plan(dt_util.now())
    await executor.async_check()
    assert executor.data["external"] == []
    assert hass.states.get("number.discharge_limit").state == "0.0"


async def test_a_forced_charge_is_not_put_back(hass: HomeAssistant, freezer) -> None:
    freezer.move_to("2026-10-04T01:00:00+02:00")
    install_devices(hass)
    hass.states.async_set(
        "number.discharge_limit",
        "-40",
        {"min": -100, "max": 100, "step": 1, "unit_of_measurement": "%"},
    )
    put(hass, "switch.discharge_limit", "on")
    config = configured(fronius_battery())
    executor, _ = await make_executor(hass, config, night_plan(dt_util.now()))
    await executor.async_check()
    assert executor.data["saved"]["number.discharge_limit"] == 100
    freezer.move_to("2026-10-04T05:01:00+02:00")
    await executor.async_check()
    assert float(hass.states.get("number.discharge_limit").state) == 100
