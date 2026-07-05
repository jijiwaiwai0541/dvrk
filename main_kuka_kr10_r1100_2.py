import sympy

from data import RobotModel
from dynamics import Dynamics
from kinematics import Geometry
from robot_def import RobotDef, new_sym
from utils import save_data


ROBOT_NAME = 'KUKA KR10-R1100-2'
MODEL_NAME = 'kuka_kr10_r1100_2'
MODEL_FOLDER = 'data/' + MODEL_NAME + '/model/'


def build_robot_def():
    q1, q2, q3, q4, q5, q6 = new_sym('q1,q2,q3,q4,q5,q6')
    pi = sympy.pi
    no_spring = None

    base = 0
    l1 = 1
    l2 = 2
    l3 = 3
    l4 = 4
    l5 = 5
    l6 = 6
    use_motor_inertia = True

    # RobotDef uses modified DH in the order:
    # (link_num, prev_link_num, succ_link_num, a, alpha, d, theta, use_inertia, use_Ia, use_friction, spring_dl)
    # use_Ia adds an equivalent joint-side motor/gear inertia term Ia_i * ddq_i.
    dh = [
        (base, -1, [l1], 0, 0, 0, 0, False, False, False, no_spring),
        (l1, base, [l2], 0, 0, 0.400, q1, True, use_motor_inertia, True, no_spring),
        (l2, l1, [l3], 0.025, -pi / 2, 0, q2, True, use_motor_inertia, True, no_spring),
        (l3, l2, [l4], 0.560, 0, 0, q3 - pi / 2, True, use_motor_inertia, True, no_spring),
        (l4, l3, [l5], 0.025, -pi / 2, 0.515, q4, True, use_motor_inertia, True, no_spring),
        (l5, l4, [l6], 0, pi / 2, 0, q5, True, use_motor_inertia, True, no_spring),
        (l6, l5, [], 0, -pi / 2, 0.090, q6 + pi, True, use_motor_inertia, True, no_spring),
    ]

    friction_type = ['Coulomb', 'viscous']
    return RobotDef(dh, dh_convention='mdh', friction_type=friction_type)


def build_robot_model(save_model=True):
    robot_def = build_robot_def()

    print('Building model for {}'.format(ROBOT_NAME))
    print('Coordinates: {}'.format(robot_def.coordinates))
    print('Joint types: {}'.format(robot_def.coordinates_joint_type))

    geom = Geometry(robot_def)
    dyn = Dynamics(robot_def, geom)
    robot_model = RobotModel(dyn)

    if save_model:
        save_data(MODEL_FOLDER, MODEL_NAME, robot_model)
        print('Saved model to {}{}.pkl'.format(MODEL_FOLDER, MODEL_NAME))

    return robot_def, geom, dyn, robot_model


def print_identified_parameters(robot_model):
    print('Base parameters ({}):'.format(robot_model.base_num))
    for i, p in enumerate(robot_model.base_param):
        print('[{:02d}] {}'.format(i + 1, p))


if __name__ == '__main__':
    _, _, dyn, robot_model = build_robot_model(save_model=True)
    print('Base parameter count: {}'.format(dyn.base_num))
    print('Stored base parameter count: {}'.format(len(robot_model.base_param)))
    print_identified_parameters(robot_model)
