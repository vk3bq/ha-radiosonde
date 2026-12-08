import ipaddress
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .const import DOMAIN
from .api import fetch
from .adsb_api import discover_endpoint

class BalloonTrackerConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1
    async def async_step_user(self, user_input=None):
        return self.async_show_menu(step_id='user', menu_options=['autorx','horus','adsb','combined'])
    async def async_step_autorx(self, user_input=None):
        errors = {}
        if user_input is not None:
            url = user_input['url'].strip().rstrip('/')
            try:
                await fetch(async_get_clientsession(self.hass), url)
            except Exception:
                errors['base']='cannot_connect'
            else:
                await self.async_set_unique_id('autorx:'+url)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title='Auto-RX '+url,data={'source':'autorx','url':url})
        return self.async_show_form(step_id='autorx',data_schema=vol.Schema({vol.Required('url'):str}),errors=errors)
    async def async_step_horus(self, user_input=None):
        errors={}
        if user_input is not None:
            try:
                host=str(ipaddress.IPv4Address(user_input['host']))
            except ValueError:
                errors['host']='invalid_host'
            else:
                await self.async_set_unique_id('horus:'+str(user_input['port']))
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title='Horus '+host,data={**user_input,'source':'horus','host':host})
        return self.async_show_form(step_id='horus',data_schema=vol.Schema({vol.Required('host'):str,vol.Required('port',default=55672):vol.All(vol.Coerce(int),vol.Range(min=1024,max=65535))}),errors=errors)

    async def async_step_adsb(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                endpoint = await discover_endpoint(async_get_clientsession(self.hass), user_input["url"])
            except (ValueError, TimeoutError):
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id("adsb:" + endpoint)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="Local ADS-B", data={"source": "adsb", "url": endpoint})
        return self.async_show_form(step_id="adsb", data_schema=vol.Schema({vol.Required("url"): str}), errors=errors)

    async def async_step_combined(self, user_input=None):
        if user_input is not None:
            await self.async_set_unique_id("combined")
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title="Combined airborne map", data={
                "source": "combined", "include_aircraft": user_input["include_aircraft"]})
        return self.async_show_form(step_id="combined", data_schema=vol.Schema({
            vol.Required("include_aircraft", default=False): bool}))
