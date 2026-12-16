"""Состояния FSM."""

from aiogram.fsm.state import State, StatesGroup


class ChannelStates(StatesGroup):
    waiting_for_channel = State()


class ProfileStates(StatesGroup):
    waiting_for_forward = State()
